from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class EvaluationLogResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: int
    answer_id: int
    modified_by: Optional[int]
    ai_score: Optional[float]
    final_score: Optional[float]
    action: str
    reason: Optional[str]
    timestamp: datetime
