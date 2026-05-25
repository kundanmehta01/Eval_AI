from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.student_answer import StudentAnswer
    from app.models.user import User


class EvaluationLog(Base):
    """
    Immutable audit trail — one record per score change.
    Never update or delete rows; always insert.
    """
    __tablename__ = "evaluation_logs"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    answer_id: Mapped[int] = mapped_column(
        ForeignKey("student_answers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    modified_by: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    # ─── Score Snapshot ───────────────────────────────────────────
    ai_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    final_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # ─── Human Action ─────────────────────────────────────────────
    action: Mapped[str] = mapped_column(
        String(50), nullable=False
    )  # "ai_evaluated" | "teacher_reviewed" | "score_override"
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    # ─── Relationships ────────────────────────────────────────────
    answer: Mapped["StudentAnswer"] = relationship(
        "StudentAnswer", back_populates="logs"
    )
    modifier: Mapped[Optional["User"]] = relationship(
        "User", back_populates="audit_logs"
    )

    def __repr__(self) -> str:
        return (
            f"<EvaluationLog id={self.id} answer_id={self.answer_id} "
            f"action={self.action!r}>"
        )
