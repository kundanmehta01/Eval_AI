"""
Embedding Service
=================
Wraps sentence-transformers to generate embeddings and compute cosine similarity.

- Model is loaded ONCE at startup (singleton via module-level variable).
- Thread-safe for concurrent FastAPI requests.
- Swap model via EMBEDDING_MODEL env var.
"""
import logging
from functools import lru_cache
from typing import List

import numpy as np

logger = logging.getLogger(__name__)

_model = None  # Module-level singleton


def _get_model():
    """Load and cache the SentenceTransformer model."""
    global _model
    if _model is None:
        try:
            from sentence_transformers import SentenceTransformer
            from app.core.config import get_settings
            settings = get_settings()
            logger.info(f"Loading embedding model: {settings.embedding_model}")
            _model = SentenceTransformer(settings.embedding_model)
            logger.info("Embedding model loaded successfully.")
        except ImportError:
            logger.error(
                "sentence-transformers not installed. "
                "Run: pip install sentence-transformers"
            )
            raise
        except Exception as e:
            logger.exception(f"Failed to load embedding model: {e}")
            raise
    return _model


def get_embedding(text: str) -> np.ndarray:
    """
    Generate a sentence embedding for the given text.
    Returns a 1D numpy array.
    """
    model = _get_model()
    embedding = model.encode(text, normalize_embeddings=True, show_progress_bar=False)
    return embedding  # type: ignore


def get_embeddings_batch(texts: List[str]) -> List[np.ndarray]:
    """
    Generate embeddings for a batch of texts efficiently.
    """
    model = _get_model()
    embeddings = model.encode(
        texts, normalize_embeddings=True, show_progress_bar=False, batch_size=32
    )
    return list(embeddings)  # type: ignore


def cosine_similarity(vec_a: np.ndarray, vec_b: np.ndarray) -> float:
    """
    Compute cosine similarity between two normalized vectors.
    Since embeddings are L2-normalized, this is just the dot product.
    Returns a float in [-1, 1], practically [0, 1] for natural language.
    """
    return float(np.dot(vec_a, vec_b))


def compute_similarity(text_a: str, text_b: str) -> float:
    """
    High-level: compute cosine similarity between two texts.
    """
    emb_a = get_embedding(text_a)
    emb_b = get_embedding(text_b)
    return cosine_similarity(emb_a, emb_b)
