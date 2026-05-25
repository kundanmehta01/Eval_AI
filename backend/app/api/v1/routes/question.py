from fastapi import APIRouter, Depends, HTTPException, status, File, UploadFile
import json
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_teacher
from app.core.database import get_db
from app.models.exam import Exam
from app.models.question import Question
from app.models.user import User
from app.schemas.question import QuestionCreate, QuestionResponse, QuestionUpdate

router = APIRouter(prefix="/questions", tags=["Questions"])


@router.post("", response_model=QuestionResponse, status_code=status.HTTP_201_CREATED)
async def create_question(
    payload: QuestionCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    # Verify exam exists and belongs to this teacher
    exam = await _get_exam_or_403(db, payload.exam_id, current_user)

    question = Question(
        exam_id=payload.exam_id,
        question_text=payload.question_text,
        model_answer=payload.model_answer,
        total_marks=payload.total_marks,
        order=payload.order,
    )
    db.add(question)
    await db.commit()
    await db.refresh(question)
    return QuestionResponse(**question.__dict__, criteria_count=0)


@router.get("/exam/{exam_id}", response_model=list[QuestionResponse])
async def list_questions(
    exam_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Question)
        .where(Question.exam_id == exam_id)
        .order_by(Question.order)
    )
    questions = result.scalars().all()

    # Enrich with criteria count
    from sqlalchemy import func
    from app.models.criteria import Criteria

    enriched = []
    for q in questions:
        c_result = await db.execute(
            select(func.count()).where(Criteria.question_id == q.id)
        )
        c_count = c_result.scalar_one() or 0
        enriched.append(QuestionResponse(**q.__dict__, criteria_count=c_count))

    return enriched


@router.get("/{question_id}", response_model=QuestionResponse)
async def get_question(
    question_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    question = await _get_question_or_404(db, question_id)
    from sqlalchemy import func
    from app.models.criteria import Criteria
    c_result = await db.execute(
        select(func.count()).where(Criteria.question_id == question_id)
    )
    c_count = c_result.scalar_one() or 0
    return QuestionResponse(**question.__dict__, criteria_count=c_count)


@router.put("/{question_id}", response_model=QuestionResponse)
async def update_question(
    question_id: int,
    payload: QuestionUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    question = await _get_question_or_404(db, question_id)
    if payload.question_text is not None:
        question.question_text = payload.question_text
    if payload.model_answer is not None:
        question.model_answer = payload.model_answer
    if payload.total_marks is not None:
        question.total_marks = payload.total_marks
    if payload.order is not None:
        question.order = payload.order
    await db.commit()
    await db.refresh(question)
    return QuestionResponse(**question.__dict__, criteria_count=0)


@router.post("/parse-paper", status_code=status.HTTP_200_OK)
async def parse_paper(
    file: UploadFile = File(...),
    current_user: User = Depends(require_teacher),
):
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")
    
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Empty file.")
        
    try:
        from app.services.paper_parser_service import parse_question_paper
        parsed_questions = parse_question_paper(content)
        return parsed_questions
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.delete("/{question_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_question(
    question_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    question = await _get_question_or_404(db, question_id)
    await db.delete(question)
    await db.commit()


# ── Helpers ──────────────────────────────────────────────────────────────────

async def _get_question_or_404(db: AsyncSession, question_id: int) -> Question:
    result = await db.execute(select(Question).where(Question.id == question_id))
    q = result.scalar_one_or_none()
    if not q:
        raise HTTPException(status_code=404, detail="Question not found.")
    return q


async def _get_exam_or_403(db: AsyncSession, exam_id: int, user: User) -> Exam:
    result = await db.execute(select(Exam).where(Exam.id == exam_id))
    exam = result.scalar_one_or_none()
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found.")
    if user.role != "admin" and exam.teacher_id != user.id:
        raise HTTPException(status_code=403, detail="Access denied.")
    return exam
