
import json
import re
import numpy as np

from app.services.llm_service import generate_response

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
        return " ".join(
            _get_text(item)
            for item in value
        )

    if isinstance(value, dict):
        return " ".join(
            _get_text(item)
            for item in value.values()
        )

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

    # Pass every extracted resume section to the applied
    # competency evaluator.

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
# VALIDATED RESUME SKILL EVIDENCE
# =========================================

def _get_validated_resume_skills(validated_skill_evidence):
    """
    Accept the flat evidence list returned by skill_extractor.py.

    Only skills with status='supported' are included.
    Supporting evidence and source sections are preserved.
    """

    if not isinstance(validated_skill_evidence, list):
        return []

    supported_skills = []
    seen = set()

    for item in validated_skill_evidence:

        if not isinstance(item, dict):
            continue

        skill = item.get("skill")
        status = (
            item.get("status")
            or item.get("validation_status")
        )

        if not skill or status != "supported":
            continue

        skill_name = str(skill).strip()

        if not skill_name:
            continue

        key = skill_name.casefold()

        if key in seen:
            continue

        seen.add(key)

        supported_skills.append({
            "skill": skill_name,
            "source_section": item.get("source_section", ""),
            "evidence": item.get("evidence", ""),
            "status": "supported",
        })

    return supported_skills


# =========================================
# LLM SKILL EVALUATION
# =========================================

def _evaluate_skills_with_llm(
    validated_skill_evidence,
    job_requirements,
):
    """
    Evaluate candidate skills against job requirements using Groq.

    One LLM call per job.

    The LLM evaluates individual technical requirements.
    Python calculates the final skill score using fixed credits.

    Relationship credits:
        equivalent: 1.0
        strongly_related: 0.75
        partially_related: 0.5
        unrelated: 0.0
    """

    job_requirements = _get_text(job_requirements)

    if not job_requirements.strip():
        return {
            "matched_skills": [],
            "strongly_related_skills": [],
            "partially_matched_skills": [],
            "missing_skills": [],
            "skill_score": None,
            "match_details": [],
        }

    if not validated_skill_evidence:
        return {
            "matched_skills": [],
            "strongly_related_skills": [],
            "partially_matched_skills": [],
            "missing_skills": [],
            "skill_score": 0.0,
            "match_details": [],
        }

    supported_skills = _get_validated_resume_skills(
        validated_skill_evidence
    )

    if not supported_skills:
        return {
            "matched_skills": [],
            "strongly_related_skills": [],
            "partially_matched_skills": [],
            "missing_skills": [],
            "skill_score": 0.0,
            "match_details": [],
        }

 
    prompt = """
    You are an intelligent, evidence-based resume-to-job skill
    evaluation system used in a professional recruitment platform.

    Your task is to evaluate how well a candidate's demonstrated
    skills match the skills and competencies required by a job.

    This system must work with ANY type of resume and ANY type of job,
    regardless of industry, profession, seniority, or domain.

    The evaluation must cover ALL categories of skills, including
    but not limited to:

    - Technical skills
    - Programming languages and frameworks
    - Software tools and applications
    - Communication skills
    - Interpersonal skills
    - Leadership and management skills
    - Problem-solving and analytical skills
    - Organizational and administrative skills
    - Creative and design skills
    - Sales and marketing skills
    - Business and financial skills
    - Research and academic skills
    - Operational and practical skills
    - Industry-specific skills
    - Languages and language proficiency
    - Other professional or transferable skills

    Do not prioritize technical skills over other skill categories.

    ==================================================
    INPUT INFORMATION
    ==================================================

    You will receive:

    1. JOB REQUIREMENTS:
    The skills, competencies, qualifications, and responsibilities
    expected from the candidate.

    2. CANDIDATE SKILL EVIDENCE:
    A list of skills already extracted and validated from the
    candidate's resume.

    Each skill may include:
    - Skill name
    - Supporting evidence
    - Original resume section

    The candidate skills have already undergone evidence validation.

    Do not invent additional candidate skills.
    Do not assume that the candidate possesses a skill unless
    it appears in the supplied validated skill evidence.

    ==================================================
    STAGE 1: IDENTIFY JOB SKILL REQUIREMENTS
    ==================================================

    Analyse the complete job requirements and identify every
    distinct skill or competency that is relevant to performing
    the job.

    Consider skills mentioned in:

    - Explicit skill lists
    - Required qualifications
    - Job responsibilities
    - Role expectations
    - Descriptions of expected work activities
    - Management and leadership expectations
    - Communication and interpersonal expectations
    - Technical and non-technical responsibilities

    Important rules:

    1. A job requirement may contain multiple skills.
    Identify them individually.

    2. Job requirements may be written as paragraphs, bullet points,
    short phrases, or complete sentences.

    3. Identify both explicit skills and clearly implied skills
    that are directly necessary to perform a stated responsibility.

    4. Do not infer unrelated or unnecessary skills.

    5. Do not classify an entire responsibility as a skill when
    it contains multiple distinct competencies.

    6. Avoid duplicate requirements when the same skill is
    mentioned multiple times.

    7. Preserve the original meaning of each identified skill.

    8. Do not restrict skill identification to technical skills.

    ==================================================
    STAGE 2: EVALUATE CANDIDATE SKILLS
    ==================================================

    Compare every identified job skill requirement against
    the candidate's validated skills and supporting evidence.

    Evaluate the actual demonstrated capability, not merely
    similarity between skill names.

    Consider:

    - Exact skill matches
    - Equivalent terminology
    - Common alternative names
    - Closely related professional competencies
    - Transferable skills
    - Context and application of the skill
    - Supporting evidence from the resume

    RELATIONSHIP CATEGORIES:

    1. equivalent

    The candidate has demonstrated the same skill or an
    equivalent capability.

    Assign full credit.

    2. strongly_related

    The candidate has demonstrated a closely related skill
    that provides substantial transferable capability,
    but it is not fully equivalent.

    Assign substantial partial credit.

    3. partially_related

    The candidate has demonstrated a skill with some relevant
    overlap, but the demonstrated capability only partially
    satisfies the requirement.

    Assign limited partial credit.

    4. unrelated

    No meaningful relationship or transferable capability
    is demonstrated.

    Assign zero credit.

    ==================================================
    STAGE 3: EVIDENCE-BASED DECISION RULES
    ==================================================

    1. Supporting evidence must be considered for every match.

    2. A skill name alone must not automatically establish
    that the candidate has demonstrated the required capability.

    3. Consider how the candidate applied the skill in projects,
    employment, education, certifications, achievements,
    volunteering, or other resume activities.

    4. Do not assume proficiency levels that are not supported
    by the resume.

    5. Do not infer advanced expertise from basic exposure.

    6. Do not assume a candidate knows one skill merely because
    they possess another commonly associated skill.

    7. Transferable skills may receive partial credit when
    there is a genuine connection between the demonstrated
    capability and the job requirement.

    8. Do not give credit to unrelated skills simply because
    they belong to the same industry or profession.

    9. Do not use job titles alone as evidence of a skill.

    10. Do not penalize candidates for using different terminology
        when their demonstrated capability is genuinely equivalent.

    11. A candidate skill must not be used to satisfy multiple
        unrelated job requirements.

    12. Do not reward unsupported assumptions or fabricated evidence.

    ==================================================
    STAGE 4: OUTPUT
    ==================================================

    Return only valid JSON.

    For every identified job skill requirement, return:

    - job_requirement:
    The individual skill required by the job.

    - candidate_skill:
    The matching skill from the candidate's validated skill list.
    Return null if no suitable candidate skill exists.

    - relationship:
    One of:
    equivalent,
    strongly_related,
    partially_related,
    unrelated.

    - explanation:
    A concise explanation describing why the candidate skill
    does or does not satisfy the job requirement.

    - evidence:
    The actual supporting evidence supplied for the candidate skill.
    Return null if no candidate skill is matched.

    OUTPUT FORMAT:

    {
        "evaluations": [
            {
                "job_requirement": "Communication",
                "candidate_skill": "Client Communication",
                "relationship": "equivalent",
                "explanation": "The candidate has demonstrated communication through regular client interactions.",
                "evidence": "Communicated with clients to understand project requirements."
            },
            {
                "job_requirement": "Python",
                "candidate_skill": "Python",
                "relationship": "equivalent",
                "explanation": "The candidate demonstrated Python through software development projects.",
                "evidence": "Developed backend applications using Python."
            },
            {
                "job_requirement": "Leadership",
                "candidate_skill": null,
                "relationship": "unrelated",
                "explanation": "No supporting evidence of leadership was found.",
                "evidence": null
            }
        ]
    }

    IMPORTANT FINAL RULES:

    - Evaluate every distinct job skill requirement.
    - Include technical and non-technical skills.
    - Do not omit skills because they are outside your familiar domain.
    - Do not invent candidate skills or supporting evidence.
    - Do not return a match percentage.
    - Do not calculate a score.
    - Do not return Markdown or explanations outside the JSON.
    - The application will calculate the final skill score.
    """

    response = generate_response(
        messages=[
            {
                "role": "system",
                "content": prompt,
            },
            {
                "role": "user",
                "content": json.dumps(
                    {
                        "job_requirements": job_requirements,
                        "candidate_skills": supported_skills,
                    },
                    ensure_ascii=False,
                ),
            },
        ],
        response_format={"type": "json_object"},
        temperature=0.1,
        max_completion_tokens=4000,
    )

    try:
        result = json.loads(response)

    except json.JSONDecodeError as exc:
        raise ValueError(
            "LLM skill evaluation returned invalid JSON."
        ) from exc

    if not isinstance(result, dict):
        raise ValueError(
            "LLM skill evaluation must return a JSON object."
        )

    evaluations = result.get("evaluations", [])

    if not isinstance(evaluations, list):
        raise ValueError(
            "LLM evaluations output must be a list."
        )

    # Fixed credits controlled by the application.
    credit_by_relationship = {
        "equivalent": 1.0,
        "strongly_related": 0.75,
        "partially_related": 0.50,
        "unrelated": 0.0,
    }

    matched_skills = []
    strongly_related_skills = []
    partially_matched_skills = []
    missing_skills = []
    match_details = []

    seen_requirements = set()
    total_credit = 0.0
    total_requirements = 0

    for evaluation in evaluations:

        if not isinstance(evaluation, dict):
            continue

        requirement = evaluation.get("job_requirement")

        if not isinstance(requirement, str):
            continue

        requirement = requirement.strip()

        if not requirement:
            continue

        requirement_key = requirement.casefold()

        # Avoid duplicate requirement scoring.
        if requirement_key in seen_requirements:
            continue

        seen_requirements.add(requirement_key)

        relationship = str(
            evaluation.get("relationship", "unrelated")
        ).strip().lower()

        if relationship not in credit_by_relationship:
            relationship = "unrelated"

        resume_skill = evaluation.get("candidate_skill")

        if resume_skill is not None:
            resume_skill = str(resume_skill).strip()

        # Verify that the LLM references an actually supported
        # candidate skill. It cannot invent candidate skills.
        supported_skill_names = {
            item["skill"].casefold()
            for item in supported_skills
        }

        if (
            not resume_skill
            or resume_skill.casefold() not in supported_skill_names
        ):
            resume_skill = None
            relationship = "unrelated"

        credit = credit_by_relationship[relationship]

        total_requirements += 1
        total_credit += credit

        if credit == 1.0:
            matched_skills.append(requirement)

        elif credit == 0.75:
            strongly_related_skills.append(requirement)

        elif credit == 0.50:
            partially_matched_skills.append(requirement)

        else:
            missing_skills.append(requirement)

        match_details.append({
            "job_skill": requirement,
            "resume_skill": resume_skill,
            "similarity": None,
            "match_type": "llm",
            "relationship": relationship,
            "credit": credit,
            "explanation": str(
                evaluation.get("explanation", "")
            ).strip(),
        })

    if total_requirements == 0:
        raise ValueError(
            "LLM skill evaluation returned no valid requirements."
        )

    skill_score = total_credit / total_requirements

    return {
        "matched_skills": matched_skills,
        "strongly_related_skills": strongly_related_skills,
        "partially_matched_skills": partially_matched_skills,
        "missing_skills": missing_skills,
        "skill_score": skill_score,
        "match_details": match_details,
    }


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

    Skill matching:
        Groq LLM evaluates individual job skill requirements.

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

    print("\n========== LLM SKILL EVALUATION ==========")

    validated_skills = _get_validated_resume_skills(
        validated_skill_evidence
    )

    print("Total validated resume skills:", len(validated_skills))

    for item in validated_skills:
        print(
            f"Skill: {item['skill']} | "
            f"Section: {item['source_section']} | "
            f"Evidence: {item['evidence']}"
        )

    # Use explicitly supplied job skills when available.
    requirements_for_evaluation = (
        _get_text(job_skills)
        if job_skills is not None
        else job_sections["skills"]
    )

    skill_matching_result = _evaluate_skills_with_llm(
        validated_skill_evidence=validated_skills,
        job_requirements=requirements_for_evaluation,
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

    print("Skill score:", skill_score)

    print("Matched skills:", matched_skills)

    print("Strongly related skills:", strongly_related_skills)

    print("Partially matched skills:", partially_matched_skills)

    print("Missing skills:", missing_skills)

    print("==========================================\n")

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

        # Retained for backward compatibility.
        # Semantic candidate retrieval is no longer used
        # by this skill evaluator.
        "semantic_candidate_threshold": None,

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
    Rank jobs using pre-extracted resume skill evidence.

    Skill extraction must happen before calling this function.
    Each job receives its own LLM skill evaluation.
    """

    results = []

    job_skills_by_job = job_skills_by_job or {}

    for job in jobs:

        job_id = getattr(
            job,
            "id",
            None,
        )

        processed_job_skills = job_skills_by_job.get(
            job_id,
            getattr(job, "requirements", ""),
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
