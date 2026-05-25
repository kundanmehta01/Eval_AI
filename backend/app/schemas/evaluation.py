from typing import List, Optional

from pydantic import BaseModel


class HighlightSpan(BaseModel):
    """A matched text span in the student's answer for frontend highlighting."""
    start: int
    end: int
    text: str
    concept: str


class ConceptResult(BaseModel):
    """Per-concept evaluation breakdown."""
    concept: str
    concept_id: int
    marks_possible: int
    marks_awarded: float
    matched: bool
    similarity_score: float
    threshold: float
    matched_text: Optional[str] = None
    highlight_spans: List[HighlightSpan] = []


class EvaluationResult(BaseModel):
    """Full AI evaluation output — returned by evaluate endpoint and stored in DB."""
    answer_id: int
    total_score: float
    max_score: int
    confidence: float
    percentage: float
    details: List[ConceptResult]
    summary: str


class EvaluationRequest(BaseModel):
    answer_id: int
