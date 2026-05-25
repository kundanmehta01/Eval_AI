import json
import logging
from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.student_answer import StudentAnswer
from app.models.criteria import Criteria
from app.models.evaluation_log import EvaluationLog
from app.services import explain_service, scoring_service
from app.core.database import AsyncSessionLocal

logger = logging.getLogger(__name__)


async def perform_evaluation_for_answer(db: AsyncSession, answer: StudentAnswer, user_id: int) -> None:
    if answer.needs_ocr or not answer.answer_text or not answer.answer_text.strip():
        logger.warning(f"Cannot evaluate answer {answer.id}: needs OCR or missing text.")
        return

    # Load Criteria
    criteria_result = await db.execute(
        select(Criteria).where(Criteria.question_id == answer.question_id).order_by(Criteria.order)
    )
    criteria_list = criteria_result.scalars().all()

    if not criteria_list:
        logger.warning(f"Cannot evaluate answer {answer.id}: no criteria found.")
        return

    try:
        eval_result = scoring_service.evaluate_answer(
            answer_id=answer.id,
            student_answer=answer.answer_text,
            criteria=criteria_list,
        )
    except Exception as e:
        logger.exception(f"Scoring failed for answer {answer.id}: {e}")
        return

    explanation = explain_service.build_explanation(eval_result)

    answer.ai_score = eval_result.total_score
    answer.final_score = eval_result.total_score
    answer.confidence_score = eval_result.confidence
    answer.evaluation_detail = json.dumps(explanation)
    answer.status = "evaluated"
    answer.evaluated_at = datetime.now(timezone.utc)

    log = EvaluationLog(
        answer_id=answer.id,
        modified_by=user_id,
        ai_score=eval_result.total_score,
        final_score=eval_result.total_score,
        action="ai_evaluated",
        reason="Automated bulk AI evaluation",
    )
    db.add(log)
    await db.commit()
    logger.info(f"Evaluation complete for answer {answer.id}")


async def bulk_evaluate_background(answer_ids: list[int], user_id: int):
    async with AsyncSessionLocal() as db:
        for answer_id in answer_ids:
            try:
                result = await db.execute(select(StudentAnswer).where(StudentAnswer.id == answer_id))
                answer = result.scalar_one_or_none()
                if answer and answer.status in ["extracted", "pending"] and not answer.needs_ocr:
                    await perform_evaluation_for_answer(db, answer, user_id)
            except Exception as e:
                logger.error(f"Error evaluating background answer {answer_id}: {e}")
                await db.rollback()
