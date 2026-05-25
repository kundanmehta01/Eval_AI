"""
Review Route
============
Allows teachers to override AI scores and add reasons.
Every change creates an immutable EvaluationLog entry.
"""
import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_teacher
from app.core.database import get_db
from app.models.evaluation_log import EvaluationLog
from app.models.student_answer import StudentAnswer
from app.models.user import User
from app.schemas.evaluation_log import EvaluationLogResponse
from app.schemas.review import ReviewRequest, ReviewResponse

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/review", tags=["Review"])


@router.post("", response_model=ReviewResponse)
async def submit_review(
    payload: ReviewRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    """Teacher submits final score override. Always creates audit log."""
    answer = await _get_answer_or_404(db, payload.answer_id)

    # Validate score doesn't exceed question's total marks
    from app.models.question import Question
    q_result = await db.execute(
        select(Question).where(Question.id == answer.question_id)
    )
    question = q_result.scalar_one_or_none()
    if question and payload.final_score > question.total_marks:
        raise HTTPException(
            status_code=400,
            detail=f"Final score {payload.final_score} exceeds max marks {question.total_marks}.",
        )

    old_score = answer.final_score
    answer.final_score = payload.final_score
    answer.status = "reviewed"

    log = EvaluationLog(
        answer_id=answer.id,
        modified_by=current_user.id,
        ai_score=answer.ai_score,
        final_score=payload.final_score,
        action="score_override" if old_score != payload.final_score else "teacher_reviewed",
        reason=payload.reason,
    )
    db.add(log)
    await db.commit()
    await db.refresh(log)

    logger.info(
        f"Review by user {current_user.id}: answer {answer.id} "
        f"score {old_score} → {payload.final_score}"
    )

    return ReviewResponse(
        answer_id=answer.id,
        ai_score=answer.ai_score,
        final_score=payload.final_score,
        log_id=log.id,
    )


@router.get("/logs/{answer_id}", response_model=list[EvaluationLogResponse])
async def get_audit_logs(
    answer_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    """Retrieve full audit trail for a student answer."""
    result = await db.execute(
        select(EvaluationLog)
        .where(EvaluationLog.answer_id == answer_id)
        .order_by(EvaluationLog.timestamp.asc())
    )
    return result.scalars().all()


@router.get("/pending/{question_id}")
async def get_pending_reviews(
    question_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    """Return answers that have been AI-evaluated but not yet teacher-reviewed."""
    result = await db.execute(
        select(StudentAnswer).where(
            StudentAnswer.question_id == question_id,
            StudentAnswer.status == "evaluated",
        )
    )
    answers = result.scalars().all()
    return {
        "question_id": question_id,
        "pending_count": len(answers),
        "items": [
            {
                "id": a.id,
                "student_identifier": a.student_identifier,
                "ai_score": a.ai_score,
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
