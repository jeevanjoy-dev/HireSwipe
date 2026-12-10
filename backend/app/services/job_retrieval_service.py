
from functools import lru_cache

import numpy as np

from app.services.embedding_service import get_sentence_model


# Temporary in-memory job collection for retrieval testing
JOB_COLLECTION = [
    {
        "id": 1,
        "title": "Digital Marketing Specialist",
        "description": (
            "Plan and execute digital marketing campaigns across "
            "social media, search engines and email. Analyze campaign "
            "performance, optimize audience targeting and improve "
            "customer engagement and conversion rates."
        ),
        "requirements": [
            "Digital Marketing",
            "SEO",
            "Social Media Marketing",
            "Google Analytics",
            "Campaign Management",
        ],
        "experience_min": 1,
        "experience_max": 3,
    },
    {
        "id": 2,
        "title": "Human Resources Executive",
        "description": (
            "Manage recruitment activities, screen candidates, "
            "coordinate interviews and support employee onboarding. "
            "Maintain employee records and assist with HR policies "
            "and employee engagement initiatives."
        ),
        "requirements": [
            "Recruitment",
            "Candidate Screening",
            "Interview Coordination",
            "Employee Onboarding",
            "HR Management",
        ],
        "experience_min": 1,
        "experience_max": 3,
    },
    {
        "id": 3,
        "title": "Financial Analyst",
        "description": (
            "Analyze financial statements, prepare financial reports, "
            "develop budgets and forecasts, monitor financial "
            "performance and support data-driven business decisions."
        ),
        "requirements": [
            "Financial Analysis",
            "Financial Reporting",
            "Budgeting",
            "Financial Forecasting",
            "Excel",
        ],
        "experience_min": 2,
        "experience_max": 4,
    },
    {
        "id": 4,
        "title": "Graphic Designer",
        "description": (
            "Create visual designs for digital and print media. "
            "Develop brand identities, marketing materials and "
            "creative layouts while maintaining visual consistency "
            "and meeting design requirements."
        ),
        "requirements": [
            "Graphic Design",
            "Adobe Photoshop",
            "Adobe Illustrator",
            "Brand Identity",
            "Visual Communication",
        ],
        "experience_min": 1,
        "experience_max": 3,
    },
    {
        "id": 5,
        "title": "Operations Manager",
        "description": (
            "Oversee daily business operations, coordinate teams, "
            "improve operational processes, monitor performance "
            "metrics and identify opportunities to improve "
            "efficiency, productivity and resource utilization."
        ),
        "requirements": [
            "Operations Management",
            "Process Improvement",
            "Team Coordination",
            "Performance Monitoring",
            "Resource Planning",
        ],
        "experience_min": 3,
        "experience_max": 5,
    },

       {
        "id": 6,
        "title": "HR Executive",
        "description": (
            "Manage end-to-end recruitment activities, screen resumes, "
            "coordinate interviews, conduct initial candidate assessments, "
            "handle employee onboarding and maintain employee records. "
            "Support HR operations, employee engagement, performance "
            "management and implementation of HR policies."
        ),
        "requirements": [
            "Recruitment and Talent Acquisition",
            "Resume Screening",
            "Interview Coordination",
            "Employee Onboarding",
            "HR Operations",
            "Communication Skills",
            "MS Excel",
        ],
        "experience_min": 1,
        "experience_max": 3,
    }
]


def prepare_job_text(job: dict) -> str:
    """Combine job fields into searchable text."""

    return (
        f"Job Title: {job['title']}\n"
        f"Description: {job['description']}\n"
        f"Requirements: {', '.join(job['requirements'])}"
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
    min_similarity: float = 0.50,
) -> list[dict]:
    """
    Retrieve jobs using semantic similarity,
    experience filtering, and minimum similarity threshold.

    Domain-independent retrieval:
    Jobs are ranked based on semantic similarity between
    the candidate query and job information.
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

    # Apply experience eligibility filter
    eligible_indices = []

    for index, job in enumerate(JOB_COLLECTION):

        if candidate_experience is not None:

            minimum = job.get("experience_min")
            maximum = job.get("experience_max")

            if minimum is not None and candidate_experience < minimum:
                continue

            if maximum is not None and candidate_experience > maximum:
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
