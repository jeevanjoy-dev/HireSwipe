
from types import SimpleNamespace

from app.services.resume_parser import extract_resume_text
from app.services.llm_resume_extractor import extract_resume_information
from app.services.skill_extractor import extract_skill_evidence_from_resume
from app.services.job_retrieval_service import retrieve_jobs
from app.services.resume_matcher import calculate_job_match


def _get_query_text(value):
    """
    Convert different resume section formats into searchable text.
    """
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
    """
    Build a semantic search query using resume skills and projects.
    """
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
    """
    Adapt a retrieved database job dictionary into an object
    compatible with the existing resume matcher.
    """
    if isinstance(job, dict):
        return SimpleNamespace(
            id=job.get("id"),
            title=job.get("title", ""),
            description=job.get("description", ""),
            requirements=job.get("requirements", ""),
            experience_min=job.get("experience_min"),
            experience_max=job.get("experience_max"),
        )

    return job


def match_resume_to_jobs(
    db,
    resume_sections,
    validated_skill_evidence=None,
    experience_records=None,
    top_k=5,
    min_similarity=0.50,
    candidate_experience=None,
):
    """
    Retrieve relevant jobs from the database and calculate
    resume-job match scores using the existing matcher.
    """

    # Step 1: Build resume search query.
    query = build_resume_search_query(resume_sections)

    # Step 2: Retrieve relevant jobs.
    retrieved_jobs = retrieve_jobs(
        db=db,
        query=query,
        top_k=top_k,
        candidate_experience=candidate_experience,
        min_similarity=min_similarity,
    )

    ranked_jobs = []

    # Step 3: Calculate match scores using validated skill evidence.
    for retrieved_job in retrieved_jobs:

        job = _adapt_retrieved_job(retrieved_job)

        match_result = calculate_job_match(
            resume_sections=resume_sections,
            job=job,
            validated_skill_evidence=validated_skill_evidence,
            job_skills=job.requirements,
            experience_records=experience_records,
        )

        if match_result:
            recommendation = {
                "job_id": job.id,
                "job_title": job.title,
                "similarity": (
                    retrieved_job.get("similarity")
                    if isinstance(retrieved_job, dict)
                    else None
                ),
                **match_result,
            }

        ranked_jobs.append(recommendation)

    # Step 4: Rank jobs by match percentage.
    ranked_jobs.sort(
        key=lambda item: item.get("match_percentage", 0),
        reverse=True,
    )

    return ranked_jobs


def analyze_resume_and_recommend_jobs(
    db,
    resume_file_path,
    top_k=5,
    min_similarity=0.50,
    candidate_experience=None,
):
    """
    Extract resume information, extract validated skill evidence,
    retrieve relevant jobs and calculate matching scores.

    Resume extraction:
        1. Extract resume sections and employment records.
        2. Extract skills and validate supporting evidence.

    Matching:
        3. Retrieve relevant jobs.
        4. Calculate resume-job match scores.
        5. Rank jobs by match percentage.
    """

    if not resume_file_path:
        raise ValueError("resume_file_path is required.")

    # Step 1: Extract raw text from the resume file.
    resume_text = extract_resume_text(resume_file_path)

    # Step 2: Extract resume sections and employment records.
    resume_information = extract_resume_information(resume_text)

    resume_sections = resume_information["sections"]

    experience_records = resume_information["experience_records"]

    # Step 3: Extract skills and validate their evidence.
    # This happens only once per resume.
    validated_skill_evidence = extract_skill_evidence_from_resume(
        resume_sections
    )

    # Step 4: Retrieve jobs and calculate match scores.
    return match_resume_to_jobs(
        db=db,
        resume_sections=resume_sections,
        validated_skill_evidence=validated_skill_evidence,
        experience_records=experience_records,
        top_k=top_k,
        min_similarity=min_similarity,
        candidate_experience=candidate_experience,
    )
