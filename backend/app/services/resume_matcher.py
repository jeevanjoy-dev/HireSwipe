
import re
import numpy as np

from app.services.semantic_skill_matcher import (
    match_skill_pairs,
    SEMANTIC_CANDIDATE_THRESHOLD,
)
from app.services.skill_extractor import (
    extract_skill_evidence_from_resume,
)
from app.services.experience_duration import (
    calculate_employment_durations,
    calculate_unique_experience_months,
)
from app.services.experience_relevance_evaluator import (
    evaluate_employment_relevance,
)
from app.services.applied_competency_evaluator import (
    evaluate_applied_competency,
)
from app.services.weighted_experience import (
    calculate_weighted_relevant_experience,
)


# =========================================
# MATCHING WEIGHTS
# =========================================

SKILL_WEIGHT = 0.40
EXPERIENCE_WEIGHT = 0.30
COMPETENCY_WEIGHT = 0.30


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
    title = _get_text(getattr(job, "title", ""))
    description = _get_text(getattr(job, "description", ""))
    requirements = _get_text(getattr(job, "requirements", ""))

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
        "experience_min": getattr(job, "experience_min", None),
        "experience_max": getattr(job, "experience_max", None),
    }


# =========================================
# RESUME SECTION EXTRACTION
# =========================================

def _extract_resume_sections(
    resume_sections,
    experience_records=None,
):
    if not isinstance(resume_sections, dict):
        raise ValueError(
            "Resume sections must be a dictionary."
        )

    if experience_records is None:
        experience_records = resume_sections.get(
            "experience_records",
            [],
        )

    if not isinstance(experience_records, list):
        experience_records = []

    # Pass every extracted resume section to the applied competency
    # evaluator. Practical evidence may appear in work history,
    # projects, education, achievements, publications, or other
    # sections, regardless of the heading used in the resume.
    #
    # Keep structured experience_records separate: these records are
    # used by the employment evaluator for dates and duration and are
    # not the original resume text used for competency evidence.

    applied_evidence = {}

    for section_name, section_content in resume_sections.items():

        if section_name == "experience_records":
            continue

        section_text = _get_text(section_content)

        if section_text:
            applied_evidence[str(section_name)] = section_text

    return {
        "skills": _get_text(resume_sections.get("skills")),
        "experience": _get_text(resume_sections.get("experience")),
        "experience_records": experience_records,
        "projects": applied_evidence.get("projects", ""),
        "achievements": applied_evidence.get("achievements", ""),
        "education": applied_evidence.get("education", ""),
        "publications": applied_evidence.get("publications", ""),
        "applied_evidence": applied_evidence,
    }


# =========================================
# SKILL MATCHING
# =========================================

def _semantic_skill_matching(
    resume_skills,
    job_skills,
):
    """
    Matching priority:
      1. Exact and explicitly defined alias matches.
      2. Sentence Transformer candidate retrieval.
      3. LLM relationship classification.
      4. One-to-one assignment.

    Credits:
      exact / equivalent: 1.0
      strongly_related: 0.75
      partially_related: 0.5
      unrelated: 0.0
    """

    resume_skills = list(resume_skills.values())
    job_skills = list(job_skills.values())

    if not job_skills:
        return {
            "matched_skills": [],
            "strongly_related_skills": [],
            "partially_matched_skills": [],
            "missing_skills": [],
            "skill_score": None,
            "match_details": [],
        }

    if not resume_skills:
        return {
            "matched_skills": [],
            "strongly_related_skills": [],
            "partially_matched_skills": [],
            "missing_skills": job_skills,
            "skill_score": 0.0,
            "match_details": [],
        }

    used_resume_indices = set()
    used_job_indices = set()
    selected_matches = []

    # Exact and alias matching.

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

    # Retrieve and classify remaining skill pairs.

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

            if (
                local_job_index is None
                or local_resume_index is None
            ):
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

    matched_skills = [
        match["job_skill"]
        for match in selected_matches
        if match["credit"] == 1.0
    ]

    strongly_related_skills = [
        match["job_skill"]
        for match in selected_matches
        if match["credit"] == 0.75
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
            "similarity": round(match["similarity"], 4),
            "match_type": match["match_type"],
            "relationship": match["relationship"],
            "credit": match["credit"],
            "explanation": match.get("explanation", ""),
        }
        for match in selected_matches
    ]

    return {
        "matched_skills": matched_skills,
        "strongly_related_skills": strongly_related_skills,
        "partially_matched_skills": partially_matched_skills,
        "missing_skills": missing_skills,
        "skill_score": skill_score,
        "match_details": match_details,
    }


# =========================================
# WHOLE-RESUME SKILL EVIDENCE
# =========================================

def _prepare_validated_skill_evidence(
    resume_sections,
    applied_evidence,
    validated_skill_evidence=None,
):
    """
    Extract validated skills from the complete resume.

    The whole-resume extractor identifies both:
    - Explicitly listed skills.
    - Skills demonstrated through practical activities.

    Existing validated skill evidence is used as a fallback
    if the new extraction produces no results.
    """

    # Prefer the complete resume sections.
    if isinstance(resume_sections, dict) and resume_sections:

        extracted_evidence = extract_skill_evidence_from_resume(
            resume_sections
        )

        if extracted_evidence:
            return extracted_evidence

    # Fallback: use applied evidence if it contains resume sections.
    if isinstance(applied_evidence, dict) and applied_evidence:

        extracted_evidence = extract_skill_evidence_from_resume(
            applied_evidence
        )

        if extracted_evidence:
            return extracted_evidence

    # Preserve the existing validated skills as a fallback.
    if validated_skill_evidence is not None:
        return validated_skill_evidence

    return []


# =========================================
# VALIDATED RESUME SKILLS
# =========================================

def _get_validated_resume_skills(
    validated_skill_evidence,
):
    if not validated_skill_evidence:
        return {}

    if isinstance(validated_skill_evidence, dict):

        supported_items = validated_skill_evidence.get(
            "supported_skills",
            [],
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

        return _normalize_skills(supported_skills)

    if not isinstance(validated_skill_evidence, list):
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

    return _normalize_skills(supported_skills)


# =========================================
# MATCHING COMPONENT NORMALIZATION
# =========================================

def _weighted_average(components):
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
# STRUCTURED EMPLOYMENT EXPERIENCE
# =========================================

def _evaluate_structured_experience(
    experience_records,
    job,
):
    """
    Evaluate employment relevance, calculate durations,
    and calculate overlap-aware weighted experience.
    """

    if (
        not isinstance(experience_records, list)
        or not experience_records
    ):
        return None

    relevance_result = evaluate_employment_relevance(
        experience_records,
        job,
    )

    if not isinstance(relevance_result, dict):
        raise ValueError(
            "Employment relevance evaluator must return a dictionary."
        )

    evaluated_records = relevance_result.get(
        "evaluated_records",
        [],
    )

    if (
        not isinstance(evaluated_records, list)
        or not evaluated_records
    ):
        return None

    duration_records = calculate_employment_durations(
        evaluated_records
    )

    weighted_input = []

    for record in duration_records:

        processed = record.copy()

        credit = processed.get("credit")

        if credit is None:
            credit = processed.get("relevance_credit")

        if credit is None:

            classification = processed.get("classification")

            credit_by_classification = {
                "equivalent": 1.0,
                "strongly_related": 0.75,
                "partially_related": 0.50,
                "unrelated": 0.0,
            }

            credit = credit_by_classification.get(
                classification,
                0.0,
            )

        credit = float(credit)

        if not 0.0 <= credit <= 1.0:
            raise ValueError(
                f"Invalid employment relevance credit: {credit}"
            )

        processed["credit"] = credit
        weighted_input.append(processed)

    weighted_result = calculate_weighted_relevant_experience(
        weighted_input
    )

    unique_dated_months = calculate_unique_experience_months(
        duration_records
    )

    undated_months = sum(
        float(record.get("duration_months") or 0)
        for record in duration_records
        if (
            record.get("start_month") is None
            or record.get("end_month") is None
        )
    )

    total_calendar_months = (
        unique_dated_months + undated_months
    )

    # Fix for Target job: None.
    # Use the evaluator's value when available.
    # Otherwise, use the actual job title.

    target_job = (
        relevance_result.get("target_job")
        or _get_text(getattr(job, "title", ""))
        or None
    )

    return {
        "target_job": target_job,
        "evaluated_records": duration_records,
        "total_records": len(duration_records),
        "weighted_experience": weighted_result,
        "total_calendar_months": total_calendar_months,
        "total_calendar_years": round(
            total_calendar_months / 12,
            2,
        ),
        "weighted_relevant_years": weighted_result[
            "total_weighted_relevant_years"
        ],
    }


# =========================================
# RANGE-BASED EXPERIENCE SCORING
# =========================================

def _range_based_experience_score(
    candidate_years,
    minimum_years,
    maximum_years,
):
    """
    Compare weighted relevant experience against the job range.

    If maximum_years exists:
        score = candidate_years / maximum_years

    Otherwise:
        use minimum_years as the denominator.

    The score is capped at 1.0.
    """

    if candidate_years is None:
        return None

    candidate_years = float(candidate_years)

    if candidate_years < 0:
        raise ValueError(
            "Candidate experience cannot be negative."
        )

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

    if maximum is not None and maximum < minimum:
        raise ValueError(
            "Maximum experience cannot be less than minimum experience."
        )

    if maximum is not None:
        denominator = maximum

    elif minimum_years is not None:
        denominator = minimum

    else:
        return None

    if denominator <= 0:
        return None

    return float(
        np.clip(
            candidate_years / denominator,
            0.0,
            1.0,
        )
    )


# =========================================
# MAIN JOB MATCHING FUNCTION
# =========================================

def calculate_job_match(
    resume_sections,
    job,
    validated_skill_evidence=None,
    job_skills=None,
    experience_records=None,
):
    """
    Matching:
        Skills: 40%
        Experience: 30%
        Applied Competency: 30%

    Experience:
        Structured employment relevance and duration,
        converted into a range-based score using weighted relevant years.
    """

    sections = _extract_resume_sections(
        resume_sections,
        experience_records=experience_records,
    )

    print("\n========== APPLIED EVIDENCE SECTIONS ==========")

    for evidence_name, evidence_text in sections["applied_evidence"].items():

        if evidence_text:
            print(f"\n--- {evidence_name.upper()} ---")
            print(evidence_text)

    print("===============================================\n")

    job_sections = _get_job_sections(job)

    if not any([
        sections["skills"],
        sections["experience"],
        sections["experience_records"],
        sections["applied_evidence"],
    ]):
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

    validated_skill_evidence = _prepare_validated_skill_evidence(
        resume_sections=resume_sections,
        applied_evidence=sections["applied_evidence"],
        validated_skill_evidence=validated_skill_evidence,
    )
    
    print("\n========== WHOLE RESUME SKILL EXTRACTION ==========")

    print("Result type:", type(validated_skill_evidence).__name__)

    if isinstance(validated_skill_evidence, dict):

        supported_skills = validated_skill_evidence.get(
            "supported_skills", []
        )

        print("Total supported skills:", len(supported_skills))

        for item in supported_skills:

            if isinstance(item, dict):
                print(
                    f"Skill: {item.get('skill')} | "
                    f"Section: {item.get('source_section')} | "
                    f"Evidence: {item.get('evidence')}"
                )
            else:
                print("Supported skill:", item)

        print("\nUnsupported skills:")
        print(validated_skill_evidence.get("unsupported_skills", []))

    else:
        print("Unexpected result:", repr(validated_skill_evidence))

    print("===================================================")
        
    resume_skills = _get_validated_resume_skills(
        validated_skill_evidence
    )

    job_skills_normalized = _normalize_skills(
        job_skills
    )

    skill_matching_result = _semantic_skill_matching(
        resume_skills,
        job_skills_normalized,
    )

    matched_skills = skill_matching_result["matched_skills"]

    missing_skills = skill_matching_result["missing_skills"]

    strongly_related_skills = (
        skill_matching_result["strongly_related_skills"]
    )

    partially_matched_skills = (
        skill_matching_result["partially_matched_skills"]
    )

    skill_score = skill_matching_result["skill_score"]

    skill_match_details = skill_matching_result["match_details"]

    # -------------------------------------
    # 2. STRUCTURED EXPERIENCE MATCHING
    # -------------------------------------

    minimum_years = job_sections["experience_min"]
    maximum_years = job_sections["experience_max"]

    structured_experience = None

    if sections["experience_records"]:

        structured_experience = _evaluate_structured_experience(
            sections["experience_records"],
            job,
        )

    if structured_experience is not None:

        experience_details = structured_experience

        candidate_years = structured_experience[
            "weighted_relevant_years"
        ]

    else:

        # Do not use generic semantic similarity or total
        # resume-stated experience as a substitute for
        # job-specific relevant experience.

        experience_details = None
        candidate_years = None

    experience_score = _range_based_experience_score(
        candidate_years,
        minimum_years,
        maximum_years,
    )

    # -------------------------------------
    # 3. APPLIED COMPETENCY EVALUATION
    # -------------------------------------

    competency_evaluation = evaluate_applied_competency(
        resume_evidence=sections["applied_evidence"],
        job_title=job_sections["title"],
        job_description=job_sections["experience"],
        job_requirements=job_sections["skills"],
    )

    competency_score = competency_evaluation.get(
        "competency_score"
    )

    print("\n========== APPLIED COMPETENCY EVALUATION ==========")
    print("Competency status:", competency_evaluation.get("status"))
    print("Competency score:", competency_score)
    print("Total criteria:", competency_evaluation.get("total_criteria", 0))
    print("Evaluation details:", competency_evaluation.get("evaluation_details", []))
    print("====================================================\n")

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
            competency_score,
            COMPETENCY_WEIGHT,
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
        competency_score is not None
        and competency_score < 0.50
    ):

        suggestions.append(
            "Consider adding practical evidence such as projects, "
            "academic work, achievements, research, or publications "
            "that demonstrate capabilities relevant to this role."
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

        "strongly_related_skills": strongly_related_skills,

        "missing_skills": missing_skills,

        "partially_matched_skills": partially_matched_skills,

        "skill_match_details": skill_match_details,

        "semantic_candidate_threshold": (
            SEMANTIC_CANDIDATE_THRESHOLD
        ),

        "skill_score": (
            round(skill_score * 100, 2)
            if skill_score is not None
            else None
        ),

        "experience_score": (
            round(experience_score * 100, 2)
            if experience_score is not None
            else None
        ),

        "candidate_experience_years": candidate_years,

        "total_calendar_experience_years": (
            experience_details["total_calendar_years"]
            if experience_details is not None
            else None
        ),

        "weighted_relevant_experience_years": (
            experience_details["weighted_relevant_years"]
            if experience_details is not None
            else None
        ),

        "employment_evaluation": (
            experience_details["evaluated_records"]
            if experience_details is not None
            else []
        ),

        "weighted_experience_details": (
            experience_details["weighted_experience"]
            if experience_details is not None
            else None
        ),

        # Full object used by the integration test.
        "experience_details": experience_details,

        "competency_score": (
            round(competency_score * 100, 2)
            if competency_score is not None
            else None
        ),

        "competency_status": competency_evaluation.get("status"),

        "competency_total_criteria": (
            competency_evaluation.get("total_criteria", 0)
        ),

        "competency_evaluation_details": (
            competency_evaluation.get("evaluation_details", [])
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
        Dictionary mapping job IDs to preprocessed job skill lists.
    """

    results = []

    job_skills_by_job = job_skills_by_job or {}

    # Extract whole-resume skills once before evaluating multiple jobs.
    # This avoids repeating the Groq extraction request for every job.

    resume_sections_data = _extract_resume_sections(resume_sections)

    validated_skill_evidence = _prepare_validated_skill_evidence(
        resume_sections=resume_sections,
        applied_evidence=resume_sections_data["applied_evidence"],
        validated_skill_evidence=validated_skill_evidence,
    )

    for job in jobs:

        job_id = getattr(
            job,
            "id",
            None,
        )

        processed_job_skills = job_skills_by_job.get(
            job_id,
            [],
        )

        result = calculate_job_match(
            resume_sections,
            job,
            validated_skill_evidence=validated_skill_evidence,
            job_skills=processed_job_skills,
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
        key=lambda item: item["match_percentage"],
        reverse=True,
    )
