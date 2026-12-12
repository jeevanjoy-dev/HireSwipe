
from functools import lru_cache

import numpy as np
from sqlalchemy.orm import Session

from app.models.job import Job
from app.services.embedding_service import get_sentence_model


def prepare_job_text(job: Job) -> str:
    """Combine database job fields into searchable text."""

    return (
        f"Job Title: {job.title or ''}\n"
        f"Description: {job.description or ''}\n"
        f"Requirements: {job.requirements or ''}"
    )


def _get_active_jobs(db: Session) -> list[Job]:
    """
    Retrieve active, normally moderated jobs from PostgreSQL.
    """

    return (
        db.query(Job)
        .filter(
            Job.is_active.is_(True),
            Job.moderation_status == "normal",
        )
        .order_by(Job.id.asc())
        .all()
    )


def build_job_embeddings(
    jobs: list[Job],
) -> np.ndarray:
    """Generate embeddings for the supplied database jobs."""

    if not jobs:
        return np.empty((0, 0))

    model = get_sentence_model()

    job_texts = [
        prepare_job_text(job)
        for job in jobs
    ]

    embeddings = model.encode(
        job_texts,
        convert_to_numpy=True,
        normalize_embeddings=True,
    )

    return embeddings


def retrieve_jobs(
    db: Session,
    query: str,
    top_k: int = 5,
    candidate_experience: int | None = None,
    min_similarity: float = 0.50,
) -> list[dict]:
    """
    Retrieve relevant jobs from PostgreSQL using semantic similarity,
    experience filtering, and a minimum similarity threshold.
    """

    if not query or not query.strip():
        raise ValueError("Search query cannot be empty.")

    if top_k <= 0:
        raise ValueError("top_k must be greater than zero.")

    if candidate_experience is not None:
        if candidate_experience < 0:
            raise ValueError(
                "Candidate experience cannot be negative."
            )

    if not 0 <= min_similarity <= 1:
        raise ValueError(
            "min_similarity must be between 0 and 1."
        )

    # 1. Retrieve jobs from PostgreSQL.
    jobs = _get_active_jobs(db)

    if not jobs:
        return []

    # 2. Apply experience eligibility filtering.
    eligible_jobs = []

    for job in jobs:

        if candidate_experience is not None:

            minimum = job.experience_min
            maximum = job.experience_max

            if minimum is not None and candidate_experience < minimum:
                continue

            if maximum is not None and candidate_experience > maximum:
                continue

        eligible_jobs.append(job)

    if not eligible_jobs:
        return []

    # 3. Generate query embedding.
    model = get_sentence_model()

    query_embedding = model.encode(
        query.strip(),
        convert_to_numpy=True,
        normalize_embeddings=True,
    )

    # 4. Generate embeddings for eligible database jobs.
    job_embeddings = build_job_embeddings(
        eligible_jobs
    )

    # 5. Calculate cosine similarity.
    similarities = np.dot(
        job_embeddings,
        query_embedding,
    )

    # 6. Rank jobs by similarity.
    ranked_indices = np.argsort(similarities)[::-1]

    results = []

    for index in ranked_indices:

        similarity = float(similarities[index])

        if similarity < min_similarity:
            continue

        job = eligible_jobs[int(index)]

        results.append({
            "id": job.id,
            "title": job.title,
            "description": job.description,
            "requirements": job.requirements or "",
            "experience_min": job.experience_min,
            "experience_max": job.experience_max,
            "similarity": similarity,
        })

        if len(results) >= top_k:
            break

    return results
