from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel


class StudentAnswerCreate(BaseModel):
    question_id: int
    student_identifier: str
    answer_text: Optional[str] = None


class StudentAnswerResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: int
    question_id: int
    student_identifier: str
    answer_text: Optional[str]
    file_path: Optional[str]
    ai_score: Optional[float]
    final_score: Optional[float]
    confidence_score: Optional[float]
    evaluation_detail: Optional[str]  # raw JSON string
    status: str
    needs_ocr: bool
    submitted_at: datetime
    evaluated_at: Optional[datetime]


class StudentAnswerListResponse(BaseModel):
    total: int
    evaluated: int
    pending: int
    items: List[StudentAnswerResponse]
