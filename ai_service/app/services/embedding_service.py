
from functools import lru_cache

from app.utils.memory_monitor import log_memory_usage


MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"


@lru_cache(maxsize=1)
def get_sentence_model():
    """Load and cache one shared Sentence Transformer model."""

    log_memory_usage("Before Sentence Transformer loading")

    from sentence_transformers import SentenceTransformer

    model = SentenceTransformer(MODEL_NAME)

    log_memory_usage("After Sentence Transformer loading")

    return model
