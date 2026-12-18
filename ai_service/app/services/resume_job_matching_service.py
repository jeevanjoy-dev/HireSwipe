
from types import SimpleNamespace

from app.services.resume_parser import extract_resume_text
from app.services.llm_resume_extractor import extract_resume_information
from app.services.skill_extractor import extract_skill_evidence_from_resume
from app.services.job_retrieval_service import retrieve_jobs
from app.services.resume_matcher import calculate_job_match


def _get_query_text(value):
    """Convert resume section values into searchable text."""

    if value is None:
        return ""

    if isinstance(value, str):
        return value

    if isinstance(value, dict):
        return " ".join(
            _get_query_text(item)
            for item in value.values()
        )

    if isinstance(value, (list, tuple, set)):
        return " ".join(
            _get_query_text(item)
            for item in value
        )

    return str(value)


def build_resume_search_query(resume_sections):
    """Build semantic search query from skills and projects."""

    skills = _get_query_text(
        resume_sections.get("skills", [])
    )

    projects = _get_query_text(
        resume_sections.get("projects", [])
    )

    query_parts = []

    if skills:
        query_parts.append(skills)

    if projects:
        query_parts.append(projects)

    query = " ".join(query_parts).strip()

    if not query:
        raise ValueError(
            "Resume does not contain enough information "
            "to retrieve relevant jobs."
        )

    return query


def _adapt_retrieved_job(job):
    """Convert job dictionary into matcher-compatible object."""

    return SimpleNamespace(
        id=job.get("id"),
        title=job.get("title", ""),
        description=job.get("description", ""),
        requirements=job.get("requirements", ""),
        experience_min=job.get("experience_min"),
        experience_max=job.get("experience_max"),
    )


def match_resume_to_jobs(
    jobs,
    resume_sections,
    validated_skill_evidence=None,
    experience_records=None,
    top_k=5,
    min_similarity=0.50,
):
    """Retrieve relevant jobs and calculate match scores."""

    query = build_resume_search_query(resume_sections)

    retrieved_jobs = retrieve_jobs(
        jobs=jobs,
        query=query,
        top_k=top_k,
        min_similarity=min_similarity,
    )

    ranked_jobs = []

    for retrieved_job in retrieved_jobs:

        job = _adapt_retrieved_job(retrieved_job)

        match_result = calculate_job_match(
            resume_sections=resume_sections,
            job=job,
            validated_skill_evidence=validated_skill_evidence,
            job_skills=job.requirements,
            experience_records=experience_records,
        )

        if not match_result:
            continue

        recommendation = {
            "job_id": job.id,
            "job_title": job.title,
            "similarity": retrieved_job.get("similarity"),
            **match_result,
        }

        ranked_jobs.append(recommendation)

    ranked_jobs.sort(
        key=lambda item: item.get("match_percentage", 0),
        reverse=True,
    )

    return ranked_jobs


def analyze_resume_and_recommend_jobs(
    resume_bytes,
    filename,
    jobs,
    top_k=5,
    min_similarity=0.50,
):
    """
    Analyze uploaded resume and recommend supplied jobs.

    No database connection or local resume path is required.
    """

    if not resume_bytes:
        raise ValueError("Resume file is required.")

    if not jobs:
        return []

    # Step 1: Extract raw resume text.
    resume_text = extract_resume_text(
        file_bytes=resume_bytes,
        filename=filename,
    )

    # Step 2: Extract resume sections and experience records.
    resume_information = extract_resume_information(
        resume_text
    )

    resume_sections = resume_information["sections"]

    experience_records = resume_information["experience_records"]

    # Step 3: Extract validated skill evidence.
    validated_skill_evidence = extract_skill_evidence_from_resume(
        resume_sections
    )

    # Step 4: Retrieve jobs and calculate match scores.
    return match_resume_to_jobs(
        jobs=jobs,
        resume_sections=resume_sections,
        validated_skill_evidence=validated_skill_evidence,
        experience_records=experience_records,
        top_k=top_k,
        min_similarity=min_similarity,
    )
