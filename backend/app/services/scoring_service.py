"""
Scoring Service
===============
Core AI evaluation pipeline.

Algorithm:
1. Preprocess student answer text with spaCy
2. Generate Sentence-BERT embeddings for each concept AND student answer
3. For each concept:
   a. Compute cosine similarity between concept embedding and answer embedding
   b. If similarity >= min_similarity threshold → award full marks for that concept
   c. Else → 0 marks (partial could be added in Phase 2)
4. Sum marks across concepts
5. Compute confidence score

Confidence Calculation:
  - Average similarity of ALL concepts (matched + unmatched)
  - Penalize by (unmatched_concepts / total_concepts) * 0.3
  - Clamp to [0, 1]
"""
import logging
from typing import List

from app.schemas.evaluation import ConceptResult, EvaluationResult, HighlightSpan

logger = logging.getLogger(__name__)


def _compute_confidence(results: List[ConceptResult]) -> float:
    """
    Compute an overall confidence score based on similarity distribution.
    High similarity across matched concepts = high confidence.
    Many unmatched concepts = lower confidence.
    """
    if not results:
        return 0.0

    total_similarity = sum(r.similarity_score for r in results)
    avg_similarity = total_similarity / len(results)

    unmatched = sum(1 for r in results if not r.matched)
    penalty = (unmatched / len(results)) * 0.3

    confidence = max(0.0, min(1.0, avg_similarity - penalty))
    return round(confidence, 4)


def _build_summary(results: List[ConceptResult], total_score: float, max_score: int) -> str:
    matched_count = sum(1 for r in results if r.matched)
    total_concepts = len(results)
    pct = round((total_score / max_score) * 100, 1) if max_score > 0 else 0
    return (
        f"Matched {matched_count}/{total_concepts} concepts. "
        f"Total score: {total_score}/{max_score} ({pct}%)."
    )


def evaluate_answer(
    answer_id: int,
    student_answer: str,
    criteria: list,  # List of Criteria ORM objects
) -> EvaluationResult:
    """
    Main evaluation function. Pure — no DB calls.

    Args:
        answer_id: StudentAnswer.id
        student_answer: extracted text of the student's answer
        criteria: list of Criteria ORM model instances

    Returns:
        EvaluationResult schema instance
    """
    from app.services import nlp_service, embedding_service

    if not student_answer or not student_answer.strip():
        return EvaluationResult(
            answer_id=answer_id,
            total_score=0.0,
            max_score=sum(c.marks for c in criteria),
            confidence=0.0,
            percentage=0.0,
            details=[],
            summary="No answer text provided.",
        )

    # ── Step 1: Preprocess student answer ───────────────────────────────────
    cleaned_answer = nlp_service.clean_text(student_answer)
    if not cleaned_answer:
        cleaned_answer = student_answer  # fallback to raw

    # ── Step 2: Build text list for batch embedding ─────────────────────────
    # We embed: [cleaned_answer, concept_1, concept_2, ...]
    concepts_text = [c.concept for c in criteria]
    texts_to_embed = [cleaned_answer] + concepts_text

    try:
        embeddings = embedding_service.get_embeddings_batch(texts_to_embed)
    except Exception as e:
        logger.error(f"Embedding failed: {e}")
        # Graceful degradation — return 0 score, not a crash
        return EvaluationResult(
            answer_id=answer_id,
            total_score=0.0,
            max_score=sum(c.marks for c in criteria),
            confidence=0.0,
            percentage=0.0,
            details=[],
            summary=f"Evaluation failed: {str(e)}",
        )

    answer_embedding = embeddings[0]
    concept_embeddings = embeddings[1:]

    # ── Step 3: Per-concept scoring ─────────────────────────────────────────
    results: List[ConceptResult] = []
    total_score = 0.0
    max_score = 0

    for idx, (criterion, concept_emb) in enumerate(zip(criteria, concept_embeddings)):
        max_score += criterion.marks
        similarity = embedding_service.cosine_similarity(answer_embedding, concept_emb)
        matched = similarity >= criterion.min_similarity

        # Mark awarded
        marks_awarded = float(criterion.marks) if matched else 0.0

        # Highlight span generation
        highlight_spans: List[HighlightSpan] = []
        matched_text: str | None = None

        if matched:
            total_score += marks_awarded
            span_result = nlp_service.find_best_matching_window(
                student_answer, criterion.concept
            )
            if span_result:
                window_text, start_char, end_char = span_result
                matched_text = window_text
                highlight_spans.append(
                    HighlightSpan(
                        start=start_char,
                        end=end_char,
                        text=window_text,
                        concept=criterion.concept,
                    )
                )

        results.append(
            ConceptResult(
                concept=criterion.concept,
                concept_id=criterion.id,
                marks_possible=criterion.marks,
                marks_awarded=marks_awarded,
                matched=matched,
                similarity_score=round(similarity, 4),
                threshold=criterion.min_similarity,
                matched_text=matched_text,
                highlight_spans=highlight_spans,
            )
        )

    # ── Step 4: Confidence & summary ────────────────────────────────────────
    confidence = _compute_confidence(results)
    percentage = round((total_score / max_score) * 100, 2) if max_score > 0 else 0.0

    return EvaluationResult(
        answer_id=answer_id,
        total_score=round(total_score, 2),
        max_score=max_score,
        confidence=confidence,
        percentage=percentage,
        details=results,
        summary=_build_summary(results, total_score, max_score),
    )
