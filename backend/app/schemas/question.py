from typing import Optional

from pydantic import BaseModel


class QuestionCreate(BaseModel):
    exam_id: int
    question_text: str
    model_answer: str
    total_marks: int = 10
    order: int = 1


class QuestionUpdate(BaseModel):
    question_text: Optional[str] = None
    model_answer: Optional[str] = None
    total_marks: Optional[int] = None
    order: Optional[int] = None


class QuestionResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: int
    exam_id: int
    question_text: str
    model_answer: str
    total_marks: int
    order: int
    criteria_count: int = 0
