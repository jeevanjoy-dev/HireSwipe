
import numpy as np

from app.services.embedding_service import get_sentence_model
from app.utils.memory_monitor import log_memory_usage


def prepare_job_text(job: dict) -> str:
    """Combine job fields into searchable text."""

    return (
        f"Job Title: {job.get('title', '')}\n"
        f"Description: {job.get('description', '')}\n"
        f"Requirements: {job.get('requirements', '')}"
    )


def retrieve_jobs(
    jobs: list[dict],
    query: str,
    top_k: int = 5,
    min_similarity: float = 0.50,
) -> list[dict]:

    if not query or not query.strip():
        raise ValueError("Search query cannot be empty.")

    if top_k <= 0:
        raise ValueError("top_k must be greater than zero.")

    if not 0 <= min_similarity <= 1:
        raise ValueError(
            "min_similarity must be between 0 and 1."
        )

    if not jobs:
        return []

    log_memory_usage("Before job retrieval")

    model = get_sentence_model()

    log_memory_usage("After model retrieval")

    query_embedding = model.encode(
        query.strip(),
        convert_to_numpy=True,
        normalize_embeddings=True,
    )

    log_memory_usage("After query embedding")

    job_texts = [
        prepare_job_text(job)
        for job in jobs
    ]

    job_embeddings = model.encode(
        job_texts,
        convert_to_numpy=True,
        normalize_embeddings=True,
    )

    log_memory_usage("After job embeddings")

    similarities = np.dot(
        job_embeddings,
        query_embedding,
    )

    ranked_indices = np.argsort(similarities)[::-1]

    results = []

    for index in ranked_indices:

        similarity = float(similarities[index])

        if similarity < min_similarity:
            continue

        job = jobs[int(index)]

        results.append({
            **job,
            "similarity": similarity,
        })

        if len(results) >= top_k:
            break

    log_memory_usage("After job retrieval")

    return results
