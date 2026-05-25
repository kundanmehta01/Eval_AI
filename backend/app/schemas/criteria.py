from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class CriteriaCreate(BaseModel):
    question_id: int
    concept: str
    marks: int
    min_similarity: float = Field(default=0.60, ge=0.0, le=1.0)
    keywords: Optional[List[str]] = None
    order: int = 1


class CriteriaUpdate(BaseModel):
    concept: Optional[str] = None
    marks: Optional[int] = None
    min_similarity: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    keywords: Optional[List[str]] = None
    order: Optional[int] = None


class CriteriaResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: int
    question_id: int
    concept: str
    marks: int
    min_similarity: float
    keywords: Optional[Any] = None
    order: int
