from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_teacher
from app.core.database import get_db
from app.models.exam import Exam
from app.models.question import Question
from app.models.student_answer import StudentAnswer
from app.models.user import User
from app.schemas.exam import ExamCreate, ExamListResponse, ExamResponse, ExamUpdate

router = APIRouter(prefix="/exams", tags=["Exams"])


@router.post("", response_model=ExamResponse, status_code=status.HTTP_201_CREATED)
async def create_exam(
    payload: ExamCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    exam = Exam(
        title=payload.title,
        description=payload.description,
        teacher_id=current_user.id,
    )
    db.add(exam)
    await db.commit()
    await db.refresh(exam)
    return _enrich_exam(exam, 0, 0, None)


@router.get("", response_model=ExamListResponse)
async def list_exams(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
):
    # Teachers see only their own exams
    query = select(Exam).where(Exam.teacher_id == current_user.id)

    total_result = await db.execute(select(func.count()).select_from(query.subquery()))
    total = total_result.scalar_one()

    result = await db.execute(query.offset(skip).limit(limit).order_by(Exam.created_at.desc()))
    exams = result.scalars().all()

    items = []
    for exam in exams:
        q_count, a_count, avg = await _get_exam_stats(db, exam.id)
        items.append(_enrich_exam(exam, q_count, a_count, avg))

    return ExamListResponse(total=total, items=items)


@router.get("/{exam_id}", response_model=ExamResponse)
async def get_exam(
    exam_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    exam = await _get_exam_or_404(db, exam_id)
    _check_access(exam, current_user)
    q_count, a_count, avg = await _get_exam_stats(db, exam_id)
    return _enrich_exam(exam, q_count, a_count, avg)


@router.put("/{exam_id}", response_model=ExamResponse)
async def update_exam(
    exam_id: int,
    payload: ExamUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    exam = await _get_exam_or_404(db, exam_id)
    _check_access(exam, current_user)

    if payload.title is not None:
        exam.title = payload.title
    if payload.description is not None:
        exam.description = payload.description

    await db.commit()
    await db.refresh(exam)
    q_count, a_count, avg = await _get_exam_stats(db, exam_id)
    return _enrich_exam(exam, q_count, a_count, avg)


@router.delete("/{exam_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_exam(
    exam_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    exam = await _get_exam_or_404(db, exam_id)
    _check_access(exam, current_user)
    await db.delete(exam)
    await db.commit()

@router.get("/{exam_id}/scoreboard", status_code=status.HTTP_200_OK)
async def get_scoreboard(
    exam_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    exam = await _get_exam_or_404(db, exam_id)
    _check_access(exam, current_user)

    # We need to sum the final_score of StudentAnswer grouped by student_identifier 
    # where question_id belongs to the exam_id.
    query = (
        select(
            StudentAnswer.student_identifier,
            func.sum(StudentAnswer.final_score).label("total_score"),
            func.count(StudentAnswer.id).label("answers_count"),
        )
        .join(Question, StudentAnswer.question_id == Question.id)
        .where(Question.exam_id == exam_id)
        .group_by(StudentAnswer.student_identifier)
        .order_by(StudentAnswer.student_identifier)
    )
    result = await db.execute(query)
    rows = result.all()

    return {
        "exam_id": exam_id,
        "scoreboard": [
            {
                "student_identifier": row[0],
                "total_score": float(row[1] or 0),
                "answers_count": row[2]
            }
            for row in rows
        ]
    }


# ── Helpers ──────────────────────────────────────────────────────────────────

async def _get_exam_or_404(db: AsyncSession, exam_id: int) -> Exam:
    result = await db.execute(select(Exam).where(Exam.id == exam_id))
    exam = result.scalar_one_or_none()
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found.")
    return exam


def _check_access(exam: Exam, user: User) -> None:
    if exam.teacher_id != user.id:
        raise HTTPException(status_code=403, detail="Access denied.")


def _enrich_exam(
    exam: Exam,
    q_count: int,
    a_count: int,
    avg: Optional[float],
) -> ExamResponse:
    return ExamResponse(
        id=exam.id,
        title=exam.title,
        description=exam.description,
        teacher_id=exam.teacher_id,
        created_at=exam.created_at,
        question_count=q_count,
        answer_count=a_count,
        avg_score=avg,
    )


async def _get_exam_stats(db: AsyncSession, exam_id: int):
    # Question count
    q_result = await db.execute(
        select(func.count()).where(Question.exam_id == exam_id)
    )
    q_count = q_result.scalar_one() or 0

    # Answer count and avg score via subquery
    subq = select(Question.id).where(Question.exam_id == exam_id).subquery()
    a_result = await db.execute(
        select(
            func.count(StudentAnswer.id),
            func.avg(StudentAnswer.final_score),
        ).where(StudentAnswer.question_id.in_(select(subq)))
    )
    row = a_result.one()
    a_count = row[0] or 0
    avg = round(float(row[1]), 2) if row[1] is not None else None

    return q_count, a_count, avg
