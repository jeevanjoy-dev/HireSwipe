import re
import numpy as np

from app.services.embedding_service import get_sentence_model
from app.services.semantic_skill_matcher import (
    match_skill_pairs,
    SEMANTIC_CANDIDATE_THRESHOLD,
)


# =========================================
# MATCHING WEIGHTS
# =========================================

SKILL_WEIGHT = 0.40
EXPERIENCE_WEIGHT = 0.30
PROJECT_WEIGHT = 0.30

SEMANTIC_EXPERIENCE_WEIGHT = 0.60
NUMERICAL_EXPERIENCE_WEIGHT = 0.40


# =========================================
# SKILL ALIASES
# =========================================

SKILL_ALIASES = {
    "rest": "rest api",
    "rest api": "rest api",
    "rest apis": "rest api",
    "restful api": "rest api",
    "restful apis": "rest api",
}


def _canonical_skill(skill):
    """
    Convert known equivalent skill names to a
    common canonical representation.

    Only explicitly defined aliases are normalized.
    """

    skill = str(skill).strip().casefold()

    return SKILL_ALIASES.get(skill, skill)


# =========================================
# TEXT UTILITIES
# =========================================

def _get_text(value):

    if value is None:
        return ""

    if isinstance(value, (list, tuple, set)):
        return " ".join(str(item) for item in value)

    return str(value).strip()


def _normalize_skills(skills):
    """
    Normalize skill names without extracting skills.
    """

    if not skills:
        return {}

    if isinstance(skills, str):
        skills = [skills]

    normalized = {}

    for skill in skills:

        if isinstance(skill, dict):
            skill = skill.get("skill")

        if skill is None:
            continue

        display_name = str(skill).strip()

        if display_name:
            normalized[display_name.casefold()] = display_name

    return normalized


# =========================================
# JOB SECTION EXTRACTION
# =========================================

def _get_job_sections(job):

    title = _get_text(
        getattr(job, "title", "")
    )

    description = _get_text(
        getattr(job, "description", "")
    )

    requirements = _get_text(
        getattr(job, "requirements", "")
    )

    project_target = " ".join(
        part
        for part in [title, requirements]
        if part
    )

    return {
        "title": title,
        "skills": requirements,
        "experience": description,
        "projects": project_target,
        "experience_min": getattr(
            job,
            "experience_min",
            None,
        ),
        "experience_max": getattr(
            job,
            "experience_max",
            None,
        ),
    }


# =========================================
# RESUME SECTION EXTRACTION
# =========================================

def _extract_resume_sections(resume_sections):
    """
    Expected keys:
        skills
        experience
        projects
    """

    if not isinstance(resume_sections, dict):
        raise ValueError(
            "Resume sections must be a dictionary."
        )

    return {
        "skills": _get_text(
            resume_sections.get("skills")
        ),
        "experience": _get_text(
            resume_sections.get("experience")
        ),
        "projects": _get_text(
            resume_sections.get("projects")
        ),
    }


# =========================================
# SEMANTIC SIMILARITY
# =========================================

def _semantic_similarity(
    resume_section,
    job_section,
):
    """
    Sentence Transformer cosine similarity.

    No TF-IDF or LLM is used here.
    """

    resume_section = _get_text(resume_section)
    job_section = _get_text(job_section)

    if not resume_section or not job_section:
        return None

    model = get_sentence_model()

    embeddings = model.encode(
        [
            resume_section,
            job_section,
        ],
        normalize_embeddings=True,
        convert_to_numpy=True,
    )

    similarity = float(
        np.dot(
            embeddings[0],
            embeddings[1],
        )
    )

    return float(
        np.clip(
            similarity,
            0.0,
            1.0,
        )
    )


# =========================================
# SKILL MATCHING
# =========================================

def _semantic_skill_matching(resume_skills, job_skills):
    """
    Match validated resume skills against job requirements.

    Matching priority:
      1. Exact and explicitly defined alias matches.
      2. Sentence Transformer retrieves potentially related pairs.
      3. The LLM classifies each retrieved pair.
      4. A one-to-one assignment applies deterministic credit.

    Credit:
      exact / equivalent:1.0
      strongly_related: 0.75
      partially_related: 0.5
      unrelated: 0.0

    Embedding similarity is used only for candidate retrieval and
    tie-breaking. It does not decide whether a skill is a match.
    """

    resume_skills = list(resume_skills.values())
    job_skills = list(job_skills.values())

    if not job_skills:
        return {
            "matched_skills": [],
            "partially_matched_skills": [],
            "missing_skills": [],
            "skill_score": None,
            "match_details": [],
        }

    if not resume_skills:
        return {
            "matched_skills": [],
            "partially_matched_skills": [],
            "missing_skills": job_skills,
            "skill_score": 0.0,
            "match_details": [],
        }

    used_resume_indices = set()
    used_job_indices = set()
    selected_matches = []

    # 1. Exact and explicitly defined alias matches.

    resume_canonical = [
        _canonical_skill(skill)
        for skill in resume_skills
    ]

    job_canonical = [
        _canonical_skill(skill)
        for skill in job_skills
    ]

    for job_index, job_skill in enumerate(job_skills):

        for resume_index, resume_skill in enumerate(resume_skills):

            if job_index in used_job_indices:
                continue

            if resume_index in used_resume_indices:
                continue

            if job_canonical[job_index] == resume_canonical[resume_index]:

                selected_matches.append({
                    "job_index": job_index,
                    "resume_index": resume_index,
                    "job_skill": job_skill,
                    "resume_skill": resume_skill,
                    "similarity": 1.0,
                    "relationship": "exact",
                    "credit": 1.0,
                    "match_type": "exact_or_alias",
                })

                used_job_indices.add(job_index)
                used_resume_indices.add(resume_index)

                break

    # 2. Retrieve and classify remaining skill pairs.

    remaining_job_indices = [
        index
        for index in range(len(job_skills))
        if index not in used_job_indices
    ]

    remaining_resume_indices = [
        index
        for index in range(len(resume_skills))
        if index not in used_resume_indices
    ]

    if remaining_job_indices and remaining_resume_indices:

        remaining_job_skills = [
            job_skills[index]
            for index in remaining_job_indices
        ]

        remaining_resume_skills = [
            resume_skills[index]
            for index in remaining_resume_indices
        ]

        semantic_result = match_skill_pairs(
            resume_skills=remaining_resume_skills,
            job_skills=remaining_job_skills,
        )

        credit_by_relationship = {
            "equivalent": 1.0,
            "strongly_related": 0.75,
            "partially_related": 0.5,
            "unrelated": 0.0,
        }

        candidate_matches = []

        for decision in semantic_result.get("decisions", []):

            relationship = decision.get("relationship")

            credit = credit_by_relationship.get(
                relationship,
                0.0,
            )

            # Unrelated pairs receive no credit
            # and do not consume either skill.

            if credit <= 0.0:
                continue

            local_job_index = next(
                (
                    index
                    for index, skill in enumerate(remaining_job_skills)
                    if skill == decision.get("job_skill")
                ),
                None,
            )

            local_resume_index = next(
                (
                    index
                    for index, skill in enumerate(remaining_resume_skills)
                    if skill == decision.get("resume_skill")
                ),
                None,
            )

            if local_job_index is None or local_resume_index is None:
                continue

            candidate_matches.append({
                "job_index": remaining_job_indices[local_job_index],
                "resume_index": remaining_resume_indices[local_resume_index],
                "job_skill": decision["job_skill"],
                "resume_skill": decision["resume_skill"],
                "similarity": float(
                    decision.get("similarity", 0.0)
                ),
                "relationship": relationship,
                "credit": credit,
                "match_type": "semantic",
                "explanation": decision.get("explanation", ""),
            })

        # Prefer full-credit relationships,
        # then higher retrieval similarity.

        candidate_matches.sort(
            key=lambda item: (
                item["credit"],
                item["similarity"],
            ),
            reverse=True,
        )

        # Enforce one-to-one matching.

        for match in candidate_matches:

            job_index = match["job_index"]
            resume_index = match["resume_index"]

            if job_index in used_job_indices:
                continue

            if resume_index in used_resume_indices:
                continue

            used_job_indices.add(job_index)
            used_resume_indices.add(resume_index)

            selected_matches.append(match)

    # 3. Calculate skill categories and weighted skill score.

    matched_skills = [
        match["job_skill"]
        for match in selected_matches
        if match["credit"] in (1.0,0.75)
    ]

    partially_matched_skills = [
        match["job_skill"]
        for match in selected_matches
        if match["credit"] == 0.5
    ]

    missing_skills = [
        job_skills[index]
        for index in range(len(job_skills))
        if index not in used_job_indices
    ]

    total_credit = sum(
        match["credit"]
        for match in selected_matches
    )

    skill_score = total_credit / len(job_skills)

    match_details = [
        {
            "job_skill": match["job_skill"],
            "resume_skill": match["resume_skill"],
            "similarity": round(
                match["similarity"],
                4,
            ),
            "match_type": match["match_type"],
            "relationship": match["relationship"],
            "credit": match["credit"],
            "explanation": match.get("explanation", ""),
        }
        for match in selected_matches
    ]

    return {
        "matched_skills": matched_skills,
        "partially_matched_skills": partially_matched_skills,
        "missing_skills": missing_skills,
        "skill_score": skill_score,
        "match_details": match_details,
    }


# =========================================
# NUMERICAL EXPERIENCE EXTRACTION
# =========================================

def _extract_years_of_experience(text):
    """
    Extract explicitly stated experience durations.

    Supports years and months.
    """

    if not text:
        return None

    patterns = [
        (
            r"(\d+(?:\.\d+)?)\s*\+?\s*"
            r"(?:years?|yrs?)\s*(?:of\s+)?"
            r"(?:professional\s+)?experience",
            1.0,
        ),
        (
            r"experience\s*(?:of\s+)?"
            r"(\d+(?:\.\d+)?)\s*\+?\s*"
            r"(?:years?|yrs?)",
            1.0,
        ),
        (
            r"(\d+(?:\.\d+)?)\s*\+?\s*"
            r"months?\s*(?:of\s+)?experience",
            1 / 12,
        ),
        (
            r"experience\s*(?:of\s+)?"
            r"(\d+(?:\.\d+)?)\s*\+?\s*months?",
            1 / 12,
        ),
    ]

    matches = []

    for pattern, multiplier in patterns:

        for match in re.finditer(
            pattern,
            text,
            re.IGNORECASE,
        ):

            matches.append(
                float(match.group(1))
                * multiplier
            )

    return (
        max(matches)
        if matches
        else None
    )


# =========================================
# NUMERICAL EXPERIENCE SCORING
# =========================================

def _numerical_experience_score(
    candidate_years,
    minimum_years,
    maximum_years,
):
    """
    Compare candidate experience with the job's
    stated experience requirement.

    Maximum experience is not used as a penalty.
    """

    if candidate_years is None:
        return None

    if (
        minimum_years is None
        and maximum_years is None
    ):
        return None

    minimum = (
        float(minimum_years)
        if minimum_years is not None
        else 0.0
    )

    maximum = (
        float(maximum_years)
        if maximum_years is not None
        else None
    )

    if minimum < 0:

        raise ValueError(
            "Minimum experience cannot be negative."
        )

    if (
        maximum is not None
        and maximum < minimum
    ):

        raise ValueError(
            "Maximum experience cannot be less "
            "than minimum experience."
        )

    if candidate_years < minimum:

        if minimum == 0:
            return 1.0

        return float(
            np.clip(
                candidate_years / minimum,
                0.0,
                1.0,
            )
        )

    return 1.0


# =========================================
# VALIDATED RESUME SKILLS
# =========================================

def _get_validated_resume_skills(
    validated_skill_evidence,
):
    """
    Accept validator output in either format:

    1. Structured validator result:
       {
            "supported_skills": [...]
       }

    2. Flat list:
       [
            {"skill": "Python", "status": "supported"}
       ]

    Structured supported_skills are trusted as the
    validator's already-filtered output.

    Flat-list entries require an explicit supported
    status.
    """

    if not validated_skill_evidence:
        return {}

    # STRUCTURED VALIDATOR OUTPUT

    if isinstance(validated_skill_evidence, dict):

        supported_items = (
            validated_skill_evidence.get(
                "supported_skills",
                [],
            )
        )

        if not isinstance(supported_items, list):
            return {}

        supported_skills = []

        for item in supported_items:

            if isinstance(item, str):

                supported_skills.append(item)

            elif isinstance(item, dict):

                skill = item.get("skill")

                if skill:
                    supported_skills.append(skill)

        return _normalize_skills(
            supported_skills
        )

    # FLAT LIST FORMAT

    if not isinstance(
        validated_skill_evidence,
        list,
    ):
        return {}

    supported_skills = []

    for item in validated_skill_evidence:

        if not isinstance(item, dict):
            continue

        skill = item.get("skill")

        status = (
            item.get("status")
            or item.get("validation_status")
        )

        if status == "supported" and skill:

            supported_skills.append(skill)

    return _normalize_skills(
        supported_skills
    )


# =========================================
# MATCHING COMPONENT NORMALIZATION
# =========================================

def _weighted_average(components):
    """
    Normalize weighted scores using only available
    components.

    components:
        [(score, weight), ...]
    """

    available = [
        (score, weight)
        for score, weight in components
        if score is not None
    ]

    if not available:
        return None

    total_weight = sum(
        weight
        for _, weight in available
    )

    if total_weight == 0:
        return None

    return sum(
        score * weight
        for score, weight in available
    ) / total_weight


# =========================================
# MAIN JOB MATCHING FUNCTION
# =========================================

def calculate_job_match(
    resume_sections,
    job,
    validated_skill_evidence=None,
    job_skills=None,
):
    """
    Calculate compatibility between structured resume
    sections and a job object.

    Matching:

        Skills: 40%
        Experience: 30%
        Projects: 30%

    Experience:

        Semantic: 60%
        Numerical: 40%

    Skills:

        Exact and alias matching first.
        Sentence Transformer candidate retrieval followed by LLM
        relationship classification and weighted skill credit.

    Skill extraction and job-skill preprocessing
    must happen outside this function.
    """

    sections = _extract_resume_sections(
        resume_sections
    )

    job_sections = _get_job_sections(
        job
    )

    if not any(sections.values()):

        raise ValueError(
            "Resume sections cannot all be empty."
        )

    if not any([
        job_sections["skills"],
        job_sections["experience"],
        job_sections["projects"],
    ]):

        raise ValueError(
            "Job information cannot be empty."
        )

    # -------------------------------------
    # 1. TECHNICAL SKILL MATCHING
    # -------------------------------------

    resume_skills = (
        _get_validated_resume_skills(
            validated_skill_evidence
        )
    )

    job_skills_normalized = (
        _normalize_skills(
            job_skills
        )
    )

    skill_matching_result = (
        _semantic_skill_matching(
            resume_skills,
            job_skills_normalized,
        )
    )

    matched_skills = (
        skill_matching_result["matched_skills"]
    )

    missing_skills = (
        skill_matching_result["missing_skills"]
    )

    partially_matched_skills = (
        skill_matching_result["partially_matched_skills"]
    )

    skill_score = (
        skill_matching_result["skill_score"]
    )

    skill_match_details = (
        skill_matching_result["match_details"]
    )

    # -------------------------------------
    # 2. EXPERIENCE MATCHING
    # -------------------------------------

    experience_semantic_score = (
        _semantic_similarity(
            sections["experience"],
            job_sections["experience"],
        )
    )

    candidate_years = (
        _extract_years_of_experience(
            sections["experience"]
        )
    )

    minimum_years = (
        job_sections["experience_min"]
    )

    maximum_years = (
        job_sections["experience_max"]
    )

    # Attempt explicit experience extraction from
    # the job description when the Job model fields
    # are not populated.

    if (
        minimum_years is None
        and maximum_years is None
    ):

        description_years = (
            _extract_years_of_experience(
                job_sections["experience"]
            )
        )

        if description_years is not None:

            minimum_years = (
                description_years
            )

    numerical_score = (
        _numerical_experience_score(
            candidate_years,
            minimum_years,
            maximum_years,
        )
    )

    experience_score = (
        _weighted_average([
            (
                experience_semantic_score,
                SEMANTIC_EXPERIENCE_WEIGHT,
            ),
            (
                numerical_score,
                NUMERICAL_EXPERIENCE_WEIGHT,
            ),
        ])
    )

    # -------------------------------------
    # 3. PROJECT MATCHING
    # -------------------------------------

    project_score = (
        _semantic_similarity(
            sections["projects"],
            job_sections["projects"],
        )
    )

    # -------------------------------------
    # 4. FINAL MATCH SCORE
    # -------------------------------------

    final_score = _weighted_average([
        (
            skill_score,
            SKILL_WEIGHT,
        ),
        (
            experience_score,
            EXPERIENCE_WEIGHT,
        ),
        (
            project_score,
            PROJECT_WEIGHT,
        ),
    ])

    if final_score is None:
        final_score = 0.0

    # -------------------------------------
    # 5. SUGGESTIONS
    # -------------------------------------

    suggestions = []

    if missing_skills:

        suggestions.append(
            "Consider highlighting relevant experience "
            "or projects related to these skills if you "
            "genuinely have them: "
            + ", ".join(missing_skills)
        )

    if (
        experience_score is not None
        and experience_score < 0.50
    ):

        suggestions.append(
            "Consider describing your experience using "
            "examples that demonstrate the responsibilities "
            "of this role."
        )

    if (
        project_score is not None
        and project_score < 0.50
    ):

        suggestions.append(
            "Consider adding more details about your "
            "projects, your contributions, and the "
            "technologies you used."
        )

    if not suggestions:

        suggestions.append(
            "Your resume shows alignment with "
            "the job requirements."
        )

    # -------------------------------------
    # 6. RETURN RESULTS
    # -------------------------------------

    return {

        "match_percentage": round(
            final_score * 100,
            2,
        ),

        "matched_skills": matched_skills,

        "missing_skills": missing_skills,

        "partially_matched_skills": partially_matched_skills,

        "skill_match_details": (
            skill_match_details
        ),

        "semantic_candidate_threshold": (
            SEMANTIC_CANDIDATE_THRESHOLD
        ),

        "skill_score": (
            round(
                skill_score * 100,
                2,
            )
            if skill_score is not None
            else None
        ),

        "experience_score": (
            round(
                experience_score * 100,
                2,
            )
            if experience_score is not None
            else None
        ),

        "experience_semantic_score": (
            round(
                experience_semantic_score * 100,
                2,
            )
            if experience_semantic_score is not None
            else None
        ),

        "numerical_experience_score": (
            round(
                numerical_score * 100,
                2,
            )
            if numerical_score is not None
            else None
        ),

        "candidate_experience_years": (
            candidate_years
        ),

        "project_score": (
            round(
                project_score * 100,
                2,
            )
            if project_score is not None
            else None
        ),

        "suggestions": suggestions,
    }


# =========================================
# JOB RANKING
# =========================================

def rank_jobs(
    resume_sections,
    jobs,
    validated_skill_evidence=None,
    job_skills_by_job=None,
):
    """
    Rank jobs using preprocessed skill data.

    job_skills_by_job:
        Dictionary mapping job IDs to preprocessed
        job skill lists.
    """

    results = []

    job_skills_by_job = (
        job_skills_by_job or {}
    )

    for job in jobs:

        job_id = getattr(
            job,
            "id",
            None,
        )

        processed_job_skills = (
            job_skills_by_job.get(
                job_id,
                [],
            )
        )

        result = calculate_job_match(
            resume_sections,
            job,
            validated_skill_evidence=(
                validated_skill_evidence
            ),
            job_skills=(
                processed_job_skills
            ),
        )

        results.append({

            "job_id": job_id,

            "job_title": getattr(
                job,
                "title",
                "",
            ),

            **result,
        })

    return sorted(
        results,
        key=lambda item: (
            item["match_percentage"]
        ),
        reverse=True,
    )