
import re

from app.services.job_information_extractor import JobExtractionResult


# Standardize only known equivalent names.
SKILL_ALIASES = {
    "python programming": "Python",
    "rest api": "REST APIs",
    "rest apis": "REST APIs",
    "fast api": "FastAPI",
    "sql alchemy": "SQLAlchemy",
    "postgre sql": "PostgreSQL",
    "amazon web services": "AWS",
}


def normalize_text(value: str) -> str:
    """Remove unnecessary whitespace and normalize text."""
    return re.sub(r"\s+", " ", value).strip()


def normalize_item(value: str) -> str:
    """Normalize a single extracted item."""
    cleaned = normalize_text(value)

    if not cleaned:
        return ""

    alias_key = cleaned.casefold()

    if alias_key in SKILL_ALIASES:
        return SKILL_ALIASES[alias_key]

    return cleaned


def clean_list(values: list[str]) -> list[str]:
    """
    Clean list values, normalize known aliases,
    and remove case-insensitive duplicates.
    """
    cleaned_values = []
    seen = set()

    for value in values:
        if not isinstance(value, str):
            continue

        normalized = normalize_item(value)

        if not normalized:
            continue

        duplicate_key = normalized.casefold()

        if duplicate_key not in seen:
            seen.add(duplicate_key)
            cleaned_values.append(normalized)

    return cleaned_values


def process_job_data(
    job_data: JobExtractionResult,
) -> JobExtractionResult:
    """
    Process extracted job information before embedding generation.
    Preserves the existing extraction schema.
    """

    return job_data.model_copy(
        update={
            "required_skills": clean_list(job_data.required_skills),
            "preferred_skills": clean_list(job_data.preferred_skills),
            "responsibilities": clean_list(job_data.responsibilities),
            "technologies": clean_list(job_data.technologies),
            "education_requirements": clean_list(
                job_data.education_requirements
            ),
            "job_domain": (
                normalize_text(job_data.job_domain)
                if job_data.job_domain
                else None
            ),
        }
    )
