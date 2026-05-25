"""
NLP Service
===========
Text preprocessing using spaCy.
Provides:
  - clean_text(): lowercasing, lemmatization, stop-word removal
  - tokenize(): sentence splitting
  - find_best_matching_sentence(): identifies the sentence in student answer
    most similar to a concept (for highlight generation)
"""
import logging
from functools import lru_cache
from typing import List, Optional, Tuple

logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def _load_spacy_model(model_name: str = "en_core_web_sm"):
    """Load spaCy model once and cache it."""
    try:
        import spacy
        nlp = spacy.load(model_name)
        logger.info(f"spaCy model '{model_name}' loaded successfully.")
        return nlp
    except OSError:
        logger.warning(
            f"spaCy model '{model_name}' not found. "
            "Run: python -m spacy download en_core_web_sm"
        )
        return None
    except ImportError:
        logger.error("spaCy not installed.")
        return None


def get_nlp():
    """Get the cached spaCy NLP instance."""
    from app.core.config import get_settings
    settings = get_settings()
    return _load_spacy_model(settings.spacy_model)


def clean_text(text: str) -> str:
    """
    Preprocess text: lowercase, lemmatize, remove stop words and punctuation.
    Falls back to simple lowercase strip if spaCy unavailable.
    """
    if not text or not text.strip():
        return ""

    nlp = get_nlp()
    if nlp is None:
        return text.lower().strip()

    doc = nlp(text.lower())
    tokens = [
        token.lemma_
        for token in doc
        if not token.is_stop and not token.is_punct and token.lemma_.strip()
    ]
    return " ".join(tokens)


def get_sentences(text: str) -> List[str]:
    """
    Split text into sentences using spaCy's sentencizer.
    Falls back to simple period splitting if spaCy unavailable.
    """
    if not text or not text.strip():
        return []

    nlp = get_nlp()
    if nlp is None:
        return [s.strip() for s in text.split(".") if s.strip()]

    doc = nlp(text)
    return [sent.text.strip() for sent in doc.sents if sent.text.strip()]


def find_best_matching_window(
    text: str, concept: str, window_size: int = 3
) -> Optional[Tuple[str, int, int]]:
    """
    Find the window of consecutive sentences in 'text' that best matches 'concept'.
    Used for generating highlight spans.

    Returns:
        (matched_text, start_char, end_char) or None
    """
    sentences = get_sentences(text)
    if not sentences:
        return None

    best_window_text = None
    best_score = -1.0
    best_start_char = 0
    best_end_char = 0

    # Build character offsets for each sentence
    char_offsets: List[Tuple[int, int]] = []
    current_pos = 0
    for sent in sentences:
        start = text.find(sent, current_pos)
        if start == -1:
            start = current_pos
        end = start + len(sent)
        char_offsets.append((start, end))
        current_pos = end

    # Sliding window over sentences
    for i in range(len(sentences)):
        window = sentences[i : i + window_size]
        window_text = " ".join(window)
        # Simple keyword overlap score for window selection
        concept_words = set(concept.lower().split())
        window_words = set(window_text.lower().split())
        overlap = len(concept_words & window_words)
        score = overlap / max(len(concept_words), 1)

        if score > best_score:
            best_score = score
            best_window_text = window_text
            best_start_char = char_offsets[i][0]
            best_end_char = char_offsets[min(i + window_size - 1, len(sentences) - 1)][1]

    if best_window_text and best_score > 0:
        return (best_window_text, best_start_char, best_end_char)

    # Fallback: return first N sentences
    fallback = " ".join(sentences[:window_size])
    return (fallback, 0, len(fallback)) if fallback else None
