from datetime import datetime
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.question import Question
    from app.models.evaluation_log import EvaluationLog


class StudentAnswer(Base):
    __tablename__ = "student_answers"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    question_id: Mapped[int] = mapped_column(
        ForeignKey("questions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    student_identifier: Mapped[str] = mapped_column(
        String(255), nullable=False, index=True
    )
    answer_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    file_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    # ─── AI Evaluation Fields ─────────────────────────────────────
    ai_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    final_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    confidence_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    # JSON: full explainability payload from scoring_service
    evaluation_detail: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # ─── Status ───────────────────────────────────────────────────
    status: Mapped[str] = mapped_column(
        String(50), default="pending", nullable=False
    )
    # pending | extracted | evaluated | reviewed

    # ─── OCR flag ─────────────────────────────────────────────────
    needs_ocr: Mapped[bool] = mapped_column(default=False, nullable=False)

    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    evaluated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # ─── Relationships ────────────────────────────────────────────
    question: Mapped["Question"] = relationship(
        "Question", back_populates="student_answers"
    )
    logs: Mapped[List["EvaluationLog"]] = relationship(
        "EvaluationLog", back_populates="answer", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return (
            f"<StudentAnswer id={self.id} student={self.student_identifier!r} "
            f"status={self.status}>"
        )
