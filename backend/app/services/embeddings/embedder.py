"""Sentence Transformers embedding service."""

import threading
from typing import List

import numpy as np

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)

_emb_lock = threading.Lock()
_emb_model = None
_emb_model_name = None


def get_sentence_transformer():
    global _emb_model, _emb_model_name
    settings = get_settings()
    model_name = settings.EMBEDDING_MODEL

    with _emb_lock:
        if _emb_model is None or _emb_model_name != model_name:
            from sentence_transformers import SentenceTransformer

            logger.info("Loading SentenceTransformer model: %s", model_name)
            _emb_model = SentenceTransformer(model_name, device="cpu")
            _emb_model_name = model_name
    return _emb_model


def encode_texts(texts: List[str]) -> np.ndarray:
    """Compute L2-normalized dense embeddings for a list of strings."""
    if not texts:
        return np.zeros((0, 384), dtype=np.float32)

    model = get_sentence_transformer()
    vecs = model.encode(
        texts,
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=False,
    )
    return np.asarray(vecs, dtype=np.float32)
