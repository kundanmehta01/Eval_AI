from typing import Optional

from pydantic import BaseModel, Field


class ReviewRequest(BaseModel):
    answer_id: int
    final_score: float = Field(..., ge=0)
    reason: Optional[str] = None


class ReviewResponse(BaseModel):
    answer_id: int
    ai_score: Optional[float]
    final_score: float
    log_id: int
    message: str = "Review saved successfully"
