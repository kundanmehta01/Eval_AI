from typing import TYPE_CHECKING, List

from sqlalchemy import ForeignKey, Integer, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.exam import Exam
    from app.models.criteria import Criteria
    from app.models.student_answer import StudentAnswer


class Question(Base):
    __tablename__ = "questions"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    exam_id: Mapped[int] = mapped_column(
        ForeignKey("exams.id", ondelete="CASCADE"), nullable=False, index=True
    )
    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    model_answer: Mapped[str] = mapped_column(Text, nullable=False)
    total_marks: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    order: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    # ─── Relationships ────────────────────────────────────────────
    exam: Mapped["Exam"] = relationship("Exam", back_populates="questions")
    criteria: Mapped[List["Criteria"]] = relationship(
        "Criteria", back_populates="question", cascade="all, delete-orphan"
    )
    student_answers: Mapped[List["StudentAnswer"]] = relationship(
        "StudentAnswer", back_populates="question", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Question id={self.id} exam_id={self.exam_id}>"
