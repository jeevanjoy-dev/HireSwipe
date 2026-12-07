
from app.services.embedding_service import get_sentence_model
from app.services.job_information_extractor import JobExtractionResult


def prepare_job_embedding_text(
    title: str,
    job: JobExtractionResult,
) -> str:
    """Prepare structured job information for embedding generation."""

    sections = [
        f"Job Title: {title}",
        f"Job Domain: {job.job_domain or ''}",
        f"Required Skills: {', '.join(job.required_skills)}",
        f"Preferred Skills: {', '.join(job.preferred_skills)}",
        f"Responsibilities: {' '.join(job.responsibilities)}",
        f"Technologies: {', '.join(job.technologies)}",
        f"Education Requirements: {' '.join(job.education_requirements)}",
    ]

    return "\n".join(
        section
        for section in sections
        if section.split(":", 1)[1].strip()
    )


def generate_job_embedding(
    title: str,
    job: JobExtractionResult,
) -> list[float]:
    """Generate a normalized 384-dimensional job embedding."""

    job_text = prepare_job_embedding_text(title, job)

    if not job_text.strip():
        raise ValueError("Cannot generate embedding from empty job data.")

    model = get_sentence_model()

    embedding = model.encode(
        job_text,
        convert_to_numpy=True,
        normalize_embeddings=True,
    )

    return embedding.tolist()
