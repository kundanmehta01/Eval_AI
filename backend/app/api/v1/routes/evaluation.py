"""
Evaluation Route
================
POST /evaluate — triggers AI evaluation for a StudentAnswer.

Pipeline:
1. Load StudentAnswer from DB
2. Load Question's Criteria
3. Call scoring_service.evaluate_answer()
4. Call explain_service.build_explanation()
5. Persist results back to StudentAnswer
6. Create EvaluationLog entry
7. Return full explanation
"""
import json
import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.criteria import Criteria
from app.models.evaluation_log import EvaluationLog
from app.models.student_answer import StudentAnswer
from app.models.user import User
from app.schemas.evaluation import EvaluationRequest
from app.services import explain_service, scoring_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/evaluate", tags=["Evaluation"])


@router.post("", status_code=status.HTTP_200_OK)
async def evaluate_answer(
    payload: EvaluationRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Run AI evaluation on a StudentAnswer."""
    # ── Load Answer ──────────────────────────────────────────────────────────
    answer = await _get_answer_or_404(db, payload.answer_id)

    if answer.needs_ocr:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "status": "needs_ocr",
                "message": (
                    "This file appears to be scanned and requires OCR. "
                    "OCR support will be added in a future version. "
                    "Please upload a text-based PDF or paste the answer manually."
                ),
            },
        )

    if not answer.answer_text or not answer.answer_text.strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Answer has no text content. Please upload or enter the answer first.",
        )

    # ── Load Criteria ────────────────────────────────────────────────────────
    criteria_result = await db.execute(
        select(Criteria)
        .where(Criteria.question_id == answer.question_id)
        .order_by(Criteria.order)
    )
    criteria_list = criteria_result.scalars().all()

    if not criteria_list:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="No evaluation criteria defined for this question. Add criteria first.",
        )

    # ── AI Evaluation ────────────────────────────────────────────────────────
    logger.info(f"Starting evaluation for answer_id={answer.id}")

    try:
        eval_result = scoring_service.evaluate_answer(
            answer_id=answer.id,
            student_answer=answer.answer_text,
            criteria=criteria_list,
        )
    except Exception as e:
        logger.exception(f"Scoring failed for answer {answer.id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Evaluation engine error: {str(e)}",
        )

    # ── Build Explanation ────────────────────────────────────────────────────
    explanation = explain_service.build_explanation(eval_result)

    # ── Persist to DB ────────────────────────────────────────────────────────
    answer.ai_score = eval_result.total_score
    answer.final_score = eval_result.total_score  # default = AI score until reviewed
    answer.confidence_score = eval_result.confidence
    answer.evaluation_detail = json.dumps(explanation)
    answer.status = "evaluated"
    answer.evaluated_at = datetime.now(timezone.utc)

    # Audit log
    log = EvaluationLog(
        answer_id=answer.id,
        modified_by=current_user.id,
        ai_score=eval_result.total_score,
        final_score=eval_result.total_score,
        action="ai_evaluated",
        reason="Automated AI evaluation",
    )
    db.add(log)
    await db.commit()

    logger.info(
        f"Evaluation complete: answer_id={answer.id} "
        f"score={eval_result.total_score}/{eval_result.max_score} "
        f"confidence={eval_result.confidence}"
    )

    return {
        "answer_id": answer.id,
        "student_identifier": answer.student_identifier,
        "evaluation": explanation,
    }


@router.get("/{answer_id}", status_code=status.HTTP_200_OK)
async def get_evaluation(
    answer_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieve stored evaluation for a StudentAnswer."""
    answer = await _get_answer_or_404(db, answer_id)

    if not answer.evaluation_detail:
        raise HTTPException(
            status_code=404,
            detail="This answer has not been evaluated yet.",
        )

    return {
        "answer_id": answer.id,
        "student_identifier": answer.student_identifier,
        "answer_text": answer.answer_text,
        "ai_score": answer.ai_score,
        "final_score": answer.final_score,
        "confidence_score": answer.confidence_score,
        "status": answer.status,
        "evaluation": json.loads(answer.evaluation_detail),
    }


@router.get("/answers/{question_id}", status_code=status.HTTP_200_OK)
async def list_answers(
    question_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List all student answers for a question with their evaluation status."""
    result = await db.execute(
        select(StudentAnswer)
        .where(StudentAnswer.question_id == question_id)
        .order_by(StudentAnswer.submitted_at.desc())
    )
    answers = result.scalars().all()

    return {
        "question_id": question_id,
        "total": len(answers),
        "items": [
            {
                "id": a.id,
                "student_identifier": a.student_identifier,
                "status": a.status,
                "needs_ocr": a.needs_ocr,
                "ai_score": a.ai_score,
                "final_score": a.final_score,
                "confidence_score": a.confidence_score,
                "submitted_at": a.submitted_at,
            }
            for a in answers
        ],
    }


# ── Helper ────────────────────────────────────────────────────────────────────

async def _get_answer_or_404(db: AsyncSession, answer_id: int) -> StudentAnswer:
    result = await db.execute(
        select(StudentAnswer).where(StudentAnswer.id == answer_id)
    )
    answer = result.scalar_one_or_none()
    if not answer:
        raise HTTPException(status_code=404, detail="Student answer not found.")
    return answer
