from typing import TYPE_CHECKING, Any, Dict, Optional

from sqlalchemy import JSON, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.question import Question


class Criteria(Base):
    """
    A single evaluation concept for a question.

    Example:
        concept="OSI has 7 layers", marks=3, min_similarity=0.65
        keywords=["layer", "physical", "data link", "network"]
    """
    __tablename__ = "criteria"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    question_id: Mapped[int] = mapped_column(
        ForeignKey("questions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    concept: Mapped[str] = mapped_column(Text, nullable=False)
    marks: Mapped[int] = mapped_column(Integer, nullable=False)
    min_similarity: Mapped[float] = mapped_column(
        Float, default=0.60, nullable=False
    )
    # Optional list of keyword hints stored as JSON array
    keywords: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON, nullable=True, default=None
    )
    order: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    # ─── Relationships ────────────────────────────────────────────
    question: Mapped["Question"] = relationship("Question", back_populates="criteria")

    def __repr__(self) -> str:
        return f"<Criteria id={self.id} concept={self.concept!r} marks={self.marks}>"
