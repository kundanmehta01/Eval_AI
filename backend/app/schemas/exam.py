from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class ExamCreate(BaseModel):
    title: str
    description: Optional[str] = None


class ExamUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None


class ExamResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: int
    title: str
    description: Optional[str]
    teacher_id: int
    created_at: datetime
    question_count: int = 0
    answer_count: int = 0
    avg_score: Optional[float] = None


class ExamListResponse(BaseModel):
    total: int
    items: list[ExamResponse]
