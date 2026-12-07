
from functools import lru_cache

import numpy as np

from app.services.embedding_service import get_sentence_model


# Temporary in-memory job collection for retrieval testing
JOB_COLLECTION = [
    {
        "id": 1,
        "title": "Python Backend Developer",
        "description": (
            "Develop backend applications using Python, Django, "
            "FastAPI, REST APIs and PostgreSQL. Work with databases "
            "and build scalable backend services."
        ),
        "requirements": ["Python", "Django", "FastAPI", "PostgreSQL"],
        "job_domain": "Backend Development",
        "experience_min": 2,
        "experience_max": None,
    },
    {
        "id": 2,
        "title": "AI/ML Engineer",
        "description": (
            "Develop machine learning models using Python, "
            "Scikit-learn, TensorFlow and PyTorch. Work on data "
            "preprocessing, model training and evaluation."
        ),
        "requirements": ["Python", "Machine Learning", "TensorFlow", "PyTorch"],
        "job_domain": "AI/ML",
        "experience_min": 1,
        "experience_max": None,
    },
    {
        "id": 3,
        "title": "Frontend React Developer",
        "description": (
            "Build responsive user interfaces using React, "
            "JavaScript, HTML, CSS and Next.js."
        ),
        "requirements": ["React", "JavaScript", "HTML", "CSS"],
        "job_domain": "Frontend Development",
        "experience_min": 1,
        "experience_max": 3,
    },
    {
        "id": 4,
        "title": "Data Engineer",
        "description": (
            "Build data pipelines using Python, SQL, PostgreSQL, "
            "Apache Spark and ETL processes."
        ),
        "requirements": ["Python", "SQL", "PostgreSQL", "Apache Spark"],
        "job_domain": "Data Engineering",
        "experience_min": 2,
        "experience_max": 4,
    },
    {
        "id": 5,
        "title": "Django Full Stack Developer",
        "description": (
            "Develop full stack web applications using Python, "
            "Django, Django REST Framework, React and PostgreSQL."
        ),
        "requirements": ["Python", "Django", "React", "PostgreSQL"],
        "job_domain": "Full Stack Development",
        "experience_min": 0,
        "experience_max": 2,
    },
]


def prepare_job_text(job: dict) -> str:
    """Combine job fields into searchable text."""

    return (
        f"Job Title: {job['title']}\n"
        f"Description: {job['description']}\n"
        f"Requirements: {', '.join(job['requirements'])}\n"
        f"Job Domain: {job['job_domain']}"
    )


@lru_cache(maxsize=1)
def build_job_embeddings() -> np.ndarray:
    """Generate and cache embeddings for all jobs."""

    model = get_sentence_model()

    job_texts = [
        prepare_job_text(job)
        for job in JOB_COLLECTION
    ]

    embeddings = model.encode(
        job_texts,
        convert_to_numpy=True,
        normalize_embeddings=True,
    )

    return embeddings



def retrieve_jobs(
    query: str,
    top_k: int = 5,
    candidate_experience: int | None = None,
    job_domain: str | None = None,
    min_similarity: float = 0.40,
) -> list[dict]:
    """
    Retrieve jobs using semantic similarity,
    experience filtering, job-domain filtering,
    and minimum similarity threshold.
    """

    if not query or not query.strip():
        raise ValueError("Search query cannot be empty.")

    if top_k <= 0:
        raise ValueError("top_k must be greater than zero.")

    if candidate_experience is not None:
        if candidate_experience < 0:
            raise ValueError("Candidate experience cannot be negative.")

    if not 0 <= min_similarity <= 1:
        raise ValueError("min_similarity must be between 0 and 1.")

    model = get_sentence_model()

    # Generate query embedding
    query_embedding = model.encode(
        query.strip(),
        convert_to_numpy=True,
        normalize_embeddings=True,
    )

    # Reuse cached job embeddings
    job_embeddings = build_job_embeddings()

    # Apply eligibility filters
    eligible_indices = []

    for index, job in enumerate(JOB_COLLECTION):

        # Experience filter
        if candidate_experience is not None:

            minimum = job.get("experience_min")
            maximum = job.get("experience_max")

            if minimum is not None and candidate_experience < minimum:
                continue

            if maximum is not None and candidate_experience > maximum:
                continue

        # Job-domain filter
        if job_domain:
            job_category = job.get("job_domain", "")

            if job_category.casefold() != job_domain.strip().casefold():
                continue

        eligible_indices.append(index)

    if not eligible_indices:
        return []

    # Select eligible job embeddings
    eligible_embeddings = job_embeddings[eligible_indices]

    # Calculate cosine similarity
    similarities = np.dot(
        eligible_embeddings,
        query_embedding,
    )

    # Rank jobs by similarity
    ranked_positions = np.argsort(similarities)[::-1]

    results = []

    for position in ranked_positions:

        similarity = float(similarities[position])

        # Apply minimum similarity threshold
        if similarity < min_similarity:
            continue

        original_index = eligible_indices[int(position)]
        job = JOB_COLLECTION[original_index]

        results.append({
            **job,
            "similarity": similarity,
        })

        if len(results) >= top_k:
            break

    return results
