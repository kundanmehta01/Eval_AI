from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_teacher
from app.core.database import get_db
from app.models.criteria import Criteria
from app.models.question import Question
from app.models.user import User
from app.schemas.criteria import CriteriaCreate, CriteriaResponse, CriteriaUpdate

router = APIRouter(prefix="/criteria", tags=["Criteria"])


@router.post("", response_model=CriteriaResponse, status_code=status.HTTP_201_CREATED)
async def create_criteria(
    payload: CriteriaCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    await _verify_question(db, payload.question_id)
    criteria = Criteria(
        question_id=payload.question_id,
        concept=payload.concept,
        marks=payload.marks,
        min_similarity=payload.min_similarity,
        keywords=payload.keywords,
        order=payload.order,
    )
    db.add(criteria)
    await db.commit()
    await db.refresh(criteria)
    return criteria


@router.post("/bulk", response_model=list[CriteriaResponse], status_code=status.HTTP_201_CREATED)
async def create_criteria_bulk(
    items: list[CriteriaCreate],
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    """Create multiple criteria at once — used by exam creation wizard."""
    created = []
    for payload in items:
        await _verify_question(db, payload.question_id)
        c = Criteria(
            question_id=payload.question_id,
            concept=payload.concept,
            marks=payload.marks,
            min_similarity=payload.min_similarity,
            keywords=payload.keywords,
            order=payload.order,
        )
        db.add(c)
        created.append(c)

    await db.commit()
    for c in created:
        await db.refresh(c)
    return created


@router.get("/question/{question_id}", response_model=list[CriteriaResponse])
async def list_criteria(question_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Criteria)
        .where(Criteria.question_id == question_id)
        .order_by(Criteria.order)
    )
    return result.scalars().all()


@router.get("/{criteria_id}", response_model=CriteriaResponse)
async def get_criteria(criteria_id: int, db: AsyncSession = Depends(get_db)):
    return await _get_criteria_or_404(db, criteria_id)


@router.put("/{criteria_id}", response_model=CriteriaResponse)
async def update_criteria(
    criteria_id: int,
    payload: CriteriaUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    c = await _get_criteria_or_404(db, criteria_id)
    if payload.concept is not None:
        c.concept = payload.concept
    if payload.marks is not None:
        c.marks = payload.marks
    if payload.min_similarity is not None:
        c.min_similarity = payload.min_similarity
    if payload.keywords is not None:
        c.keywords = payload.keywords
    if payload.order is not None:
        c.order = payload.order
    await db.commit()
    await db.refresh(c)
    return c


@router.delete("/{criteria_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_criteria(
    criteria_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    c = await _get_criteria_or_404(db, criteria_id)
    await db.delete(c)
    await db.commit()


# ── Helpers ──────────────────────────────────────────────────────────────────

async def _get_criteria_or_404(db: AsyncSession, criteria_id: int) -> Criteria:
    result = await db.execute(select(Criteria).where(Criteria.id == criteria_id))
    c = result.scalar_one_or_none()
    if not c:
        raise HTTPException(status_code=404, detail="Criteria not found.")
    return c


async def _verify_question(db: AsyncSession, question_id: int) -> None:
    result = await db.execute(select(Question).where(Question.id == question_id))
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail=f"Question {question_id} not found.")
