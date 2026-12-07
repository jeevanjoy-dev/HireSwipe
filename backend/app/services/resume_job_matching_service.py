from types import SimpleNamespace

from app.services.job_retrieval_service import retrieve_jobs
from app.services.resume_matcher import calculate_job_match


# =========================================
# RESUME QUERY PREPARATION
# =========================================

def _get_query_text(value):
    """
    Convert resume section content into searchable text.
    """

    if value is None:
        return ""

    if isinstance(value, dict):
        return " ".join(
            str(item)
            for item in value.values()
            if item
        )

    if isinstance(value, (list, tuple, set)):
        return " ".join(
            str(item)
            for item in value
            if item
        )

    return str(value).strip()


def build_resume_search_query(resume_sections):
    """
    Build a semantic retrieval query from resume skills
    and projects.
    """

    if not isinstance(resume_sections, dict):
        raise ValueError(
            "Resume sections must be a dictionary."
        )

    skills = _get_query_text(
        resume_sections.get("skills")
    )

    projects = _get_query_text(
        resume_sections.get("projects")
    )

    query_parts = []

    if skills:
        query_parts.append(
            f"Technical skills: {skills}"
        )

    if projects:
        query_parts.append(
            f"Projects and technical work: {projects}"
        )

    query = " ".join(query_parts).strip()

    if not query:
        raise ValueError(
            "Resume must contain skills or projects "
            "to retrieve relevant jobs."
        )

    return query


# =========================================
# JOB ADAPTER
# =========================================

def _adapt_retrieved_job(job):
    """
    Convert a retrieved job dictionary into an object
    compatible with the existing resume matcher.
    """

    return SimpleNamespace(
        id=job.get("id"),
        title=job.get("title", ""),
        description=job.get("description", ""),
        requirements=job.get("requirements", []),
        experience_min=job.get("experience_min"),
        experience_max=job.get("experience_max"),
        job_domain=job.get("job_domain"),
    )


# =========================================
# RESUME TO JOB MATCHING PIPELINE
# =========================================

def match_resume_to_jobs(
    resume_sections,
    validated_skill_evidence=None,
    experience_records=None,
    top_k=5,
    job_domain=None,
    min_similarity=0.40,
    candidate_experience=None,
):
    """
    Retrieve relevant jobs using semantic similarity
    and rank them using the existing detailed resume
    matching algorithm.

    Retrieval similarity and detailed match percentage
    are returned separately.
    """

    # -------------------------------------
    # 1. BUILD RESUME SEARCH QUERY
    # -------------------------------------

    query = build_resume_search_query(
        resume_sections
    )

    # -------------------------------------
    # 2. RETRIEVE RELEVANT JOBS
    # -------------------------------------

    retrieved_jobs = retrieve_jobs(
        query=query,
        top_k=top_k,
        candidate_experience=candidate_experience,
        job_domain=job_domain,
        min_similarity=min_similarity,
    )

    if not retrieved_jobs:
        return []

    # -------------------------------------
    # 3. DETAILED MATCHING
    # -------------------------------------

    results = []

    for retrieved_job in retrieved_jobs:

        # Convert dictionary into a compatible object.
        job_object = _adapt_retrieved_job(
            retrieved_job
        )

        # Pass the original requirements list to
        # the existing skill-matching algorithm.
        job_requirements = retrieved_job.get(
            "requirements",
            [],
        )

        match_result = calculate_job_match(
            resume_sections=resume_sections,
            job=job_object,
            validated_skill_evidence=validated_skill_evidence,
            job_skills=job_requirements,
            experience_records=experience_records,
        )

        # ---------------------------------
        # 4. COMBINE RETRIEVAL AND MATCHING
        # ---------------------------------

        results.append({
            "job_id": retrieved_job.get("id"),
            "job_title": retrieved_job.get("title"),
            "job_domain": retrieved_job.get("job_domain"),
            "job_description": retrieved_job.get("description"),
            "job_requirements": job_requirements,
            "experience_min": retrieved_job.get("experience_min"),
            "experience_max": retrieved_job.get("experience_max"),

            # Semantic retrieval score.
            "retrieval_similarity": round(
                retrieved_job["similarity"] * 100,
                2,
            ),

            # Existing detailed matching results.
            **match_result,
        })

    # -------------------------------------
    # 5. RANK BY DETAILED MATCH PERCENTAGE
    # -------------------------------------

    results.sort(
        key=lambda item: item["match_percentage"],
        reverse=True,
    )

    return results