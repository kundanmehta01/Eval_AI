"""
Explain Service
===============
Generates human-readable explanations from EvaluationResult.
Used by the API to return richer context for the teacher UI.
"""
from typing import List

from app.schemas.evaluation import ConceptResult, EvaluationResult


def build_explanation(result: EvaluationResult) -> dict:
    """
    Build a structured, human-readable explanation from an EvaluationResult.

    Returns dict suitable for JSON serialization and frontend rendering.
    """
    matched_concepts = [r for r in result.details if r.matched]
    missed_concepts = [r for r in result.details if not r.matched]

    explanation = {
        "score": result.total_score,
        "max_score": result.max_score,
        "percentage": result.percentage,
        "confidence": result.confidence,
        "confidence_label": _confidence_label(result.confidence),
        "summary": result.summary,
        "matched_count": len(matched_concepts),
        "missed_count": len(missed_concepts),
        "details": [
            {
                "concept": r.concept,
                "concept_id": r.concept_id,
                "matched": r.matched,
                "marks_awarded": r.marks_awarded,
                "marks_possible": r.marks_possible,
                "similarity_score": r.similarity_score,
                "threshold": r.threshold,
                "matched_text": r.matched_text,
                "highlight_spans": [s.model_dump() for s in r.highlight_spans],
                "explanation": _concept_explanation(r),
            }
            for r in result.details
        ],
        "highlights": _collect_highlights(result.details),
        "recommendations": _build_recommendations(result),
    }

    return explanation


def _confidence_label(confidence: float) -> str:
    if confidence >= 0.80:
        return "High"
    elif confidence >= 0.55:
        return "Medium"
    else:
        return "Low"


def _concept_explanation(r: ConceptResult) -> str:
    if r.matched:
        return (
            f"✓ Concept '{r.concept}' matched with {r.similarity_score:.0%} similarity "
            f"(threshold: {r.threshold:.0%}). Awarded {r.marks_awarded}/{r.marks_possible} marks."
        )
    else:
        return (
            f"✗ Concept '{r.concept}' not sufficiently covered "
            f"(similarity: {r.similarity_score:.0%}, required: {r.threshold:.0%}). "
            f"0/{r.marks_possible} marks."
        )


def _collect_highlights(details: List[ConceptResult]) -> list:
    """Flatten all highlight spans across all matched concepts."""
    spans = []
    for r in details:
        for span in r.highlight_spans:
            spans.append({
                "start": span.start,
                "end": span.end,
                "text": span.text,
                "concept": span.concept,
            })
    return spans


def _build_recommendations(result: EvaluationResult) -> List[str]:
    recommendations = []
    missed = [r for r in result.details if not r.matched]

    if result.confidence < 0.55:
        recommendations.append(
            "⚠️ Low confidence score — recommend manual review of this answer."
        )

    for r in missed:
        recommendations.append(
            f"Answer does not adequately address: '{r.concept}' "
            f"(similarity: {r.similarity_score:.0%})."
        )

    if not recommendations:
        recommendations.append("✓ All concepts addressed. No issues found.")

    return recommendations
