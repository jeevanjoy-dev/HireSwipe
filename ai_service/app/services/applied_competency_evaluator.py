import json
import re
import unicodedata

from app.services.llm_service import generate_response


# =========================================
# APPLIED COMPETENCY SCORING
# =========================================

COMPETENCY_CREDITS = {
    "clearly_demonstrated": 1.0,
    "partially_demonstrated": 0.5,
    "not_demonstrated": 0.0,
}


# =========================================
# TEXT UTILITIES
# =========================================

def _to_text(value):
    """Convert supported input values into readable text."""

    if value is None:
        return ""

    if isinstance(value, dict):
        return " ".join(
            str(item)
            for item in value.values()
            if item
        ).strip()

    if isinstance(value, (list, tuple, set)):
        return " ".join(
            str(item)
            for item in value
            if item
        ).strip()

    return str(value).strip()


def _normalize_text(value):
    """
    Normalize Unicode, whitespace and case.

    Punctuation and words are preserved so evidence
    validation remains strict.
    """

    value = unicodedata.normalize("NFKC", str(value))
    return " ".join(value.casefold().split())


def _normalize_section_name(section):
    """Normalize section names for matching."""

    section = _normalize_text(section)
    section = re.sub(r"[\s\-]+", "_", section)

    return section.strip("_")


# =========================================
# RESUME EVIDENCE PREPARATION
# =========================================

def _prepare_resume_evidence(resume_evidence):
    """
    Prepare all extracted resume sections for evaluation.

    Every non-empty text section is accepted.

    Examples:

        {
            "skills": "...",
            "experience": "...",
            "work_history": "...",
            "projects": "...",
            "education": "...",
            "achievements": "...",
            "certifications": "...",
            "custom_section": "..."
        }

    Original section names are preserved.

    Structured experience_records should not be passed
    as applied competency evidence. They are employment
    metadata used by the employment evaluator.
    """

    if isinstance(resume_evidence, str):
        resume_evidence = {
            "resume_content": resume_evidence
        }

    if not isinstance(resume_evidence, dict):
        return {}

    prepared_evidence = {}

    for section, content in resume_evidence.items():

        if not isinstance(section, str):
            continue

        # Structured employment records are not raw
        # resume text and should not be evaluated here.
        if _normalize_section_name(section) == "experience_records":
            continue

        content = _to_text(content).strip()

        if content:
            # Preserve the original section name.
            prepared_evidence[section] = content

    return prepared_evidence


def _build_section_lookup(resume_evidence):
    """
    Build a normalized section-name lookup.

    This allows the LLM to return a section name with
    different capitalization or spacing while ensuring
    that the quotation is checked against the correct
    original section.
    """

    lookup = {}

    for original_section in resume_evidence:

        normalized_section = _normalize_section_name(
            original_section
        )

        lookup[normalized_section] = original_section

    return lookup


# =========================================
# EVIDENCE EXTRACTION AND VALIDATION
# =========================================

def _extract_evidence_items(evidence):
    """
    Convert evidence into individual quotation objects.

    Preferred LLM format:

        [
            {
                "section": "experience",
                "quote": "Developed and maintained..."
            }
        ]

    Also supports plain quotation strings for
    backward compatibility.
    """

    if isinstance(evidence, list):
        raw_items = evidence

    elif isinstance(evidence, str):
        raw_items = evidence.splitlines()

        if not raw_items and evidence.strip():
            raw_items = [evidence]

    else:
        return []

    evidence_items = []

    for item in raw_items:

        if isinstance(item, dict):

            section = item.get("section", "")
            quote = item.get("quote", "")

            if not isinstance(section, str):
                continue

            if not isinstance(quote, str):
                continue

            section = section.strip()
            quote = quote.strip()

            if quote:
                evidence_items.append({
                    "section": section,
                    "quote": quote,
                })

        elif isinstance(item, str):

            quote = item.strip()

            quote = re.sub(
                r"^\s*(?:[-*•]|\d+[.)])\s*",
                "",
                quote,
            )

            quote = quote.strip(
                " \t\r\n\"'“”‘’"
            )

            if quote:
                evidence_items.append({
                    "section": None,
                    "quote": quote,
                })

    return evidence_items


def _validate_evidence(evidence, resume_evidence):
    """
    Validate every evidence quotation independently.

    If a section is supplied, the quotation must exist
    in that exact original section.

    If no section is supplied, the quotation is searched
    across all supplied sections.

    Returns:
        verified_evidence
        rejected_evidence
    """

    evidence_items = _extract_evidence_items(evidence)

    verified_evidence = []
    rejected_evidence = []

    section_lookup = _build_section_lookup(
        resume_evidence
    )

    for item in evidence_items:

        quote = item["quote"]
        section = item["section"]

        normalized_quote = _normalize_text(quote)

        if not normalized_quote:
            continue

        # -----------------------------------------
        # Validate against a specified section
        # -----------------------------------------

        if section:

            normalized_section = _normalize_section_name(
                section
            )

            original_section = section_lookup.get(
                normalized_section
            )

            if not original_section:

                rejected_evidence.append({
                    "section": section,
                    "quote": quote,
                })

                continue

            section_text = resume_evidence.get(
                original_section,
                ""
            )

            normalized_section_text = _normalize_text(
                section_text
            )

            if normalized_quote in normalized_section_text:

                verified_evidence.append({
                    "section": original_section,
                    "quote": quote,
                })

            else:

                rejected_evidence.append({
                    "section": original_section,
                    "quote": quote,
                })

        # -----------------------------------------
        # Backward compatibility: no section
        # -----------------------------------------

        else:

            matched_section = None

            for section_name, section_text in resume_evidence.items():

                normalized_section_text = _normalize_text(
                    section_text
                )

                if normalized_quote in normalized_section_text:

                    matched_section = section_name
                    break

            if matched_section:

                verified_evidence.append({
                    "section": matched_section,
                    "quote": quote,
                })

            else:

                rejected_evidence.append({
                    "section": None,
                    "quote": quote,
                })

    return verified_evidence, rejected_evidence


# =========================================
# PROMPT FORMATTING
# =========================================

def _format_evidence_for_prompt(resume_evidence):
    """Format every extracted resume section for the LLM."""

    formatted_sections = []

    for section, content in resume_evidence.items():

        formatted_sections.append(
            f"""
SECTION NAME: {section}

SECTION CONTENT:
{content}
"""
        )

    return "\n".join(formatted_sections)


def _format_allowed_sections(resume_evidence):
    """Return the exact section names supplied to the evaluator."""

    return "\n".join(
        f"- {section}"
        for section in resume_evidence.keys()
    )


# =========================================
# JSON EXTRACTION
# =========================================

def _extract_json(response):
    """Extract a JSON object from the LLM response."""

    if not response:
        raise ValueError(
            "Applied competency evaluator returned an empty response."
        )

    response = response.strip()

    response = re.sub(
        r"^```(?:json)?\s*",
        "",
        response,
        flags=re.IGNORECASE,
    )

    response = re.sub(
        r"\s*```$",
        "",
        response,
    )

    try:

        result = json.loads(response)

    except json.JSONDecodeError:

        start = response.find("{")
        end = response.rfind("}")

        if start == -1 or end <= start:
            raise ValueError(
                "Applied competency evaluator did not return valid JSON."
            )

        try:

            result = json.loads(
                response[start:end + 1]
            )

        except json.JSONDecodeError as exc:

            raise ValueError(
                "Could not parse applied competency evaluator JSON."
            ) from exc

    if not isinstance(result, dict):
        raise ValueError(
            "Applied competency evaluator must return a JSON object."
        )

    return result


# =========================================
# APPLIED COMPETENCY EVALUATION
# =========================================

def evaluate_applied_competency(
    resume_evidence,
    job_title,
    job_description,
    job_requirements,
    extraction_status=None,
):
    """
    Evaluate practical capabilities demonstrated in any
    extracted resume section against a particular job.

    Evidence may come from:

        - Professional experience
        - Work history
        - Employment history
        - Projects
        - Academic projects
        - Education
        - Achievements
        - Publications
        - Certifications
        - Other extracted resume sections

    The evaluator searches all supplied sections for
    practical activities.

    Important distinction:

        Employment evaluator:
            Measures relevant employment experience,
            role relevance, dates and duration.

        Applied competency evaluator:
            Measures practical capabilities demonstrated
            through activities actually performed.

    Employment activities may therefore be used as
    competency evidence, but job titles, dates and
    employment duration alone cannot receive credit.

    Classification credits:

        clearly_demonstrated: 1.0
        partially_demonstrated: 0.5
        not_demonstrated: 0.0

    Python validates evidence quotations and calculates
    the final numerical score.
    """

    # =========================================
    # PREPARE INPUTS
    # =========================================

    resume_evidence = _prepare_resume_evidence(
        resume_evidence
    )

    job_title = _to_text(job_title)
    job_description = _to_text(job_description)
    job_requirements = _to_text(job_requirements)

    # =========================================
    # HANDLE EXTRACTION FAILURE
    # =========================================

    if extraction_status == "extraction_failed":

        return {
            "competency_score": None,
            "competency_score_percentage": None,
            "status": "extraction_failed",
            "total_criteria": 0,
            "evaluation_details": [],
        }

    # =========================================
    # HANDLE MISSING RESUME CONTENT
    # =========================================

    if not resume_evidence:

        return {
            "competency_score": None,
            "competency_score_percentage": None,
            "status": "not_provided",
            "total_criteria": 0,
            "evaluation_details": [],
        }

    # =========================================
    # HANDLE MISSING JOB INFORMATION
    # =========================================

    if not any([
        job_title,
        job_description,
        job_requirements,
    ]):

        return {
            "competency_score": None,
            "competency_score_percentage": None,
            "status": "not_evaluated",
            "total_criteria": 0,
            "evaluation_details": [],
        }

    # =========================================
    # FORMAT RESUME EVIDENCE
    # =========================================

    formatted_evidence = _format_evidence_for_prompt(
        resume_evidence
    )

    allowed_sections = _format_allowed_sections(
        resume_evidence
    )

    # =========================================
    # APPLIED COMPETENCY EVALUATION PROMPT
    # =========================================

    prompt = """
You are a domain-independent Applied Competency Evaluator
used in a recruitment platform.

Your task is to evaluate how well a candidate has
demonstrated practical capabilities relevant to a
particular job through activities described in their resume.

The job may belong to ANY professional domain.

Never assume that the job is an IT or technical position.

Do not apply technical criteria unless they are genuinely
relevant to the supplied job.

==================================================
STEP 1: UNDERSTAND THE JOB
==================================================

Read the job title, description and requirements.

Identify the important capabilities that a successful
candidate would need to perform this job.

Consider relevant capabilities such as:

- Practical activities and tasks.
- Applying knowledge to real problems.
- Planning and organizing work.
- Analysis and problem-solving.
- Designing or developing solutions.
- Research and investigation.
- Communication and collaboration.
- Creativity and design.
- Leadership and decision-making.
- Customer, business or operational activities.
- Relevant domain-specific processes and methods.

Only consider capabilities relevant to the actual job.

==================================================
STEP 2: IDENTIFY APPLIED COMPETENCY CRITERIA
==================================================

Identify 3 to 6 distinct and meaningful criteria that
can reasonably be evaluated using the supplied resume.

Criteria must:

1. Be relevant to the supplied job.
2. Describe a meaningful capability or activity.
3. Be specific enough to evaluate using resume evidence.
4. Represent distinct capabilities.
5. Avoid repeating or overlapping the same capability.
6. Reflect the actual responsibilities of the job.
7. Be understandable and specific to the job domain.

Do not invent requirements that are not supported
by the job information.

Do not create criteria simply to reach six if doing
so would produce repetitive or irrelevant criteria.

Do not split one capability into multiple criteria
because different tools, methods or technologies were used.

==================================================
STEP 3: SEARCH ALL RESUME SECTIONS
==================================================

You will receive multiple extracted sections from the
candidate's resume.

The section names are supplied separately.

You MUST examine ALL supplied sections for practical
evidence.

Do not restrict your evaluation to a predefined list
of resume section categories.

Practical evidence may appear under headings such as:

- Experience
- Work Experience
- Work History
- Professional Experience
- Employment History
- Career History
- Projects
- Personal Projects
- Academic Projects
- Education
- Achievements
- Certifications
- Publications
- Internships
- Research
- Other custom resume headings

These are examples only. The actual supplied section
names determine the sections you can use.

IMPORTANT:

Professional experience and work history ARE valid
sources of practical competency evidence.

For example, a statement describing that the candidate
implemented a process, analyzed information, handled
customer issues, prepared reports, developed software,
managed operations or performed a practical task may
demonstrate a capability.

However, a job title, employer name, employment date
or duration alone does not demonstrate practical competency.

==================================================
STEP 4: DISTINGUISH PRACTICAL EVIDENCE FROM CLAIMS
==================================================

Evaluate what the candidate actually did.

The following do NOT independently demonstrate
applied competency:

- A job title.
- An employer name.
- Employment dates or duration.
- A list of skills.
- A list of tools or technologies.
- A degree or qualification title.
- An institution name.
- A subject or course title.
- A project title without activity details.
- An award title without an explanation of the work.
- A publication title without details of the contribution.
- A generic claim that the candidate is experienced,
  knowledgeable, skilled or capable.

Look for descriptions of actual activities.

Examples of practical evidence include:

- Developed, implemented or tested a solution.
- Analyzed data and interpreted findings.
- Conducted research or an investigation.
- Designed and completed a practical assignment.
- Resolved a customer or operational problem.
- Prepared and presented a report based on analysis.
- Organized and coordinated an actual activity.
- Built, maintained or improved a process.
- Performed a documented task using relevant methods.

These examples are illustrative. Evaluate the actual
job domain and resume content.

Do not assume that an activity occurred merely because
a candidate mentions a relevant skill or qualification.

==================================================
STEP 5: AVOID DOUBLE-COUNTING
==================================================

The recruitment platform evaluates different dimensions
separately.

The skill evaluator measures whether a candidate
possesses relevant skills.

The employment evaluator measures relevant professional
experience, role relevance, dates and duration.

This evaluator measures practical capabilities
demonstrated through actual activities.

Therefore:

1. Do not award credit merely because a skill or
   technology is mentioned.

2. Do not award credit based on job title or duration.

3. Do not infer practical capability from a role title.

4. Do not assume that a candidate performed a project
   or activity simply because they have a related skill.

5. Practical activities described in professional
   experience MAY be used as competency evidence.

6. Evaluate the activity itself, not the candidate's
   length of employment or seniority.

7. Do not award credit for an activity that is not
   supported by the supplied resume text.

The same professional experience section can provide
different information to the two evaluators:

- Employment evaluator: dates, duration and role relevance.
- Applied competency evaluator: actual activities performed.

Do not confuse these two evaluation dimensions.

==================================================
STEP 6: EVALUATE THE EVIDENCE
==================================================

Evaluate all supplied resume sections together against
every identified criterion.

Use exactly one of these classifications:

1. clearly_demonstrated

Award when the resume provides clear, direct evidence
that the candidate performed the relevant activity.

The evidence should sufficiently cover the important
aspects of the criterion.

2. partially_demonstrated

Award when the resume provides genuine and relevant
evidence of some aspects of the capability, but does
not sufficiently demonstrate the complete requirement.

Examples include:

- Performing some but not all required activities.
- Demonstrating a basic version of a more comprehensive
  responsibility.
- Completing part of a relevant process.
- Demonstrating a transferable capability without
  covering the full job-specific requirement.

Do not award partial credit merely because the
resume description is short.

3. not_demonstrated

Award when the supplied evidence provides no sufficient
evidence of the capability.

Do not assume that the candidate performed an activity
that is not mentioned.

==================================================
STEP 7: TRANSFERABLE CAPABILITIES
==================================================

Recognize transferable capabilities demonstrated
through alternative tools, methods, projects or approaches.

Do not require an exact tool, technology, method or
terminology when the evidence demonstrates an equivalent
underlying capability.

Award full credit when an alternative approach
substantially demonstrates the complete capability
required by the criterion.

Award partial credit when an alternative approach
demonstrates only a meaningful portion of the capability.

Do not assume two activities are equivalent merely
because they belong to the same professional domain.

Before assigning a classification, determine:

- What specific capability does the criterion require?
- What activity does the resume evidence demonstrate?
- Does that activity directly or equivalently demonstrate
  the required capability?
- If only partially, what meaningful aspect is demonstrated?
- What remains unsupported?

If evidence is only loosely related to the criterion,
classify it as not_demonstrated rather than
partially_demonstrated.

==================================================
STEP 8: PRACTICAL EVIDENCE PRESENCE
==================================================

Before evaluating the criteria, determine whether the
resume contains ANY genuine practical activity.

Return practical_evidence_present as:

true:
The resume contains at least one genuine description
of an activity actually performed.

false:
The resume contains no genuine practical activity.
It contains only information such as skills lists,
job titles, dates, qualifications, subject names,
tool names or unsupported general claims.

This decision is about whether practical activity
is described anywhere in the supplied resume.

It is NOT about whether that activity matches the job.

For example:

- A candidate may have practical activities that are
  unrelated to the target job. In this case,
  practical_evidence_present should be true, and the
  relevant criteria may receive zero credit.

- A candidate may have only a skills list and job title,
  without describing any activity. In this case,
  practical_evidence_present should be false.

Return practical_evidence_basis as an array of objects
containing exact quotations that demonstrate at least
one actual activity.

Each object must contain:

- section: exact original resume section name.
- quote: exact quotation from that section.

If practical_evidence_present is false, return an
empty practical_evidence_basis array.

Do not use a job title, date, skill list, qualification
title or tool name as practical evidence.

==================================================
STEP 9: EVIDENCE REQUIREMENTS
==================================================

These rules are mandatory:

1. Use only the supplied resume sections.

2. Search all supplied sections for practical evidence.

3. Never invent activities, responsibilities, tools,
   technologies, achievements or results.

4. Every evidence quotation must be copied verbatim
   from the supplied resume text.

5. Evidence must directly support the criterion.

6. A project title, qualification title, award title,
   publication title or tool name alone does not prove
   that the candidate performed an activity.

7. Return evidence as an ARRAY of objects.

8. Each evidence object must contain:

   - section: exact original source section name.
   - quote: exact quotation from that section.

9. The section field must match one of the exact section
   names supplied to you.

10. Do not invent section names or rename the supplied
    section headings.

11. Do not combine separate quotations into one sentence.

12. If multiple sections support a criterion, include
    multiple evidence objects.

13. If no relevant evidence exists for a criterion,
    return an empty evidence array and classify it
    as not_demonstrated.

14. If evidence is insufficient for full credit,
    explain exactly what is demonstrated and what
    remains unsupported.

15. Keep explanations factual, concise and specific.

16. Do not award credit based on assumptions about
    what is normally involved in a particular project,
    degree, achievement or publication.

17. Do not confuse mentioning an activity with
    actually demonstrating that it was performed.

18. Evaluate the actual capability demonstrated by
    the evidence, not merely keyword similarity,
    technology overlap or general association with
    the job domain.

19. Award partial credit only when the evidence
    demonstrates a meaningful and relevant subset
    of the required capability.

20. Explain the relationship between the demonstrated
    activity and the required capability, especially
    when awarding partial credit or recognizing an
    alternative approach.

21. Never attribute a quotation to a section unless
    it actually appears in that section.

==================================================
STEP 10: OUTPUT
==================================================

Return only valid JSON.

Use this exact structure:

{
    "practical_evidence_present": true,
    "practical_evidence_basis": [
        {
            "section": "Experience",
            "quote": "Exact quotation describing an activity"
        }
    ],
    "evaluations": [
        {
            "criterion": "A distinct job-related capability",
            "classification": "clearly_demonstrated",
            "evidence": [
                {
                    "section": "Projects",
                    "quote": "Exact quotation from the resume"
                },
                {
                    "section": "Experience",
                    "quote": "Another exact quotation from the resume"
                }
            ],
            "explanation": "Specific reason for the classification"
        }
    ]
}

Additional output requirements:

- Return between 3 and 6 distinct criteria when the
  job information supports that many meaningful criteria.
- Do not repeat criteria.
- Use only the three permitted classifications.
- Evidence must always be an array of objects.
- Every evidence object must contain section and quote.
- The section must be an exact supplied section name.
- Do not return a numerical score.
- Do not include Markdown or text outside the JSON.
"""


    # =========================================
    # USER CONTENT
    # =========================================

    user_content = f"""
JOB INFORMATION

Job title:
{job_title}

Job description:
{job_description}

Job requirements:
{job_requirements}


AVAILABLE RESUME SECTION NAMES

Use these exact section names in your evidence objects:

{allowed_sections}


CANDIDATE RESUME

Examine every supplied section. Do not ignore a section
because its heading is unfamiliar.

{formatted_evidence}
"""

    # =========================================
    # CALL LLM
    # =========================================

    response = generate_response(
        messages=[
            {
                "role": "system",
                "content": prompt,
            },
            {
                "role": "user",
                "content": user_content,
            },
        ],
        response_format={
            "type": "json_object"
        },
        temperature=0.1,
        max_completion_tokens=3000,
    )

    extracted = _extract_json(response)

    evaluations = extracted.get("evaluations")

    if not isinstance(evaluations, list):

        raise ValueError(
            "Applied competency evaluator must return an evaluations list."
        )

    # =========================================
    # VALIDATE GENERAL PRACTICAL EVIDENCE
    # =========================================

    practical_evidence_basis = extracted.get(
        "practical_evidence_basis",
        []
    )

    verified_practical_evidence, rejected_practical_evidence = (
        _validate_evidence(
            evidence=practical_evidence_basis,
            resume_evidence=resume_evidence,
        )
    )

    # =========================================
    # HANDLE NO PRACTICAL EVIDENCE
    # =========================================

    # A resume with only skills, job titles, dates or
    # qualifications should not receive an artificial
    # competency score of zero.

    if not verified_practical_evidence:

        return {
            "competency_score": None,
            "competency_score_percentage": None,
            "status": "insufficient_evidence",
            "total_criteria": 0,
            "evaluation_details": [],
        }

    # =========================================
    # HANDLE EMPTY EVALUATIONS
    # =========================================

    if not evaluations:

        return {
            "competency_score": None,
            "competency_score_percentage": None,
            "status": "not_evaluated",
            "total_criteria": 0,
            "evaluation_details": [],
        }

    # =========================================
    # PYTHON VALIDATION
    # =========================================

    evaluation_details = []
    seen_criteria = set()

    for item in evaluations:

        if not isinstance(item, dict):
            continue

        criterion = item.get("criterion")
        classification = item.get("classification")
        evidence = item.get("evidence", [])
        explanation = item.get("explanation", "")

        if not isinstance(criterion, str) or not criterion.strip():
            continue

        criterion = criterion.strip()

        criterion_key = _normalize_text(criterion)

        # Prevent duplicate criteria from inflating the score.
        if criterion_key in seen_criteria:
            continue

        seen_criteria.add(criterion_key)

        if classification not in COMPETENCY_CREDITS:

            raise ValueError(
                "Invalid applied competency classification: "
                f"{classification}"
            )

        if not isinstance(explanation, str):
            explanation = ""

        # =====================================
        # INDEPENDENT EVIDENCE VALIDATION
        # =====================================

        verified_evidence, rejected_evidence = _validate_evidence(
            evidence=evidence,
            resume_evidence=resume_evidence,
        )

        # A criterion cannot receive credit without
        # at least one independently verified quotation.

        if not verified_evidence:

            classification = "not_demonstrated"

            explanation = (
                "No verifiable resume quotation was found "
                "to support this specific competency."
            )

        elif rejected_evidence:

            explanation = (
                explanation.strip()
                + " Unverified evidence quotations were excluded."
            ).strip()

        credit = COMPETENCY_CREDITS[classification]

        evaluation_details.append({
            "criterion": criterion,
            "classification": classification,
            "credit": credit,
            "evidence": verified_evidence,
            "explanation": explanation.strip(),
        })

    # =========================================
    # HANDLE INVALID OR EMPTY CRITERIA
    # =========================================

    if not evaluation_details:

        raise ValueError(
            "Applied competency evaluator returned no valid evaluation criteria."
        )

    # =========================================
    # FINAL COMPETENCY SCORE
    # =========================================

    total_credit = sum(
        item["credit"]
        for item in evaluation_details
    )

    competency_score = (
        total_credit / len(evaluation_details)
    )

    # =========================================
    # EVALUATION STATUS
    # =========================================

    # Practical activity was independently verified.
    # Therefore, even if none of the job criteria match,
    # a score of 0 is a valid evaluated result.

    status = "evaluated"

    # =========================================
    # RETURN RESULT
    # =========================================

    return {
        "competency_score": competency_score,
        "competency_score_percentage": round(
            competency_score * 100,
            2,
        ),
        "status": status,
        "total_criteria": len(evaluation_details),
        "evaluation_details": evaluation_details,
    }