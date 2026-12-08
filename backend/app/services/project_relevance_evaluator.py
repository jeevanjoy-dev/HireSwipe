
import json
import re
import unicodedata

from app.services.llm_service import generate_response


# =========================================
# PROJECT SCORING
# =========================================

PROJECT_CREDITS = {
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
        )

    if isinstance(value, (list, tuple, set)):
        return " ".join(
            str(item)
            for item in value
            if item
        )

    return str(value).strip()


def _normalize_text(value):
    """
    Normalize Unicode, whitespace and case.

    Punctuation and words are preserved so that
    evidence validation remains strict.
    """

    value = unicodedata.normalize("NFKC", str(value))

    return " ".join(value.casefold().split())


def _extract_evidence_quotes(evidence):
    """
    Convert evidence into individual quotations.

    Supports:
    - A list of quotations.
    - A single quotation string.
    - Multiple newline-separated quotations.

    This maintains compatibility with older LLM responses.
    """

    if isinstance(evidence, list):
        raw_quotes = evidence

    elif isinstance(evidence, str):
        raw_quotes = evidence.splitlines()

        # Support a single quotation without a newline.
        if not raw_quotes and evidence.strip():
            raw_quotes = [evidence]

    else:
        return []

    quotes = []

    for quote in raw_quotes:

        if not isinstance(quote, str):
            continue

        quote = quote.strip()

        # Remove common list prefixes.
        quote = re.sub(
            r"^\s*(?:[-*•]|\d+[.)])\s*",
            "",
            quote,
        )

        # Remove surrounding quotation marks.
        quote = quote.strip(
            " \t\r\n\"'“”‘’"
        )

        if quote:
            quotes.append(quote)

    return quotes


def _validate_evidence(evidence, resume_projects):
    """
    Validate each evidence quotation independently.

    Every accepted quotation must exist in the extracted
    project section after normalization.

    Returns:
        verified_quotes: List of exact verified quotations.
        rejected_quotes: List of quotations that failed validation.
    """

    quotes = _extract_evidence_quotes(evidence)

    normalized_projects = _normalize_text(resume_projects)

    verified_quotes = []
    rejected_quotes = []

    for quote in quotes:

        normalized_quote = _normalize_text(quote)

        if not normalized_quote:
            continue

        if normalized_quote in normalized_projects:
            verified_quotes.append(quote)

        else:
            rejected_quotes.append(quote)

    return verified_quotes, rejected_quotes


def _extract_json(response):
    """Extract a JSON object from the LLM response."""

    if not response:
        raise ValueError(
            "Project evaluator returned an empty response."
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
                "Project evaluator did not return valid JSON."
            )

        try:
            result = json.loads(
                response[start:end + 1]
            )

        except json.JSONDecodeError as exc:
            raise ValueError(
                "Could not parse project evaluator JSON."
            ) from exc

    if not isinstance(result, dict):
        raise ValueError(
            "Project evaluator must return a JSON object."
        )

    return result


# =========================================
# PROJECT RELEVANCE EVALUATION
# =========================================

def evaluate_project_relevance(
    resume_projects,
    job_title,
    job_description,
    job_requirements,
):
    """
    Evaluate candidate project experience against any job role.

    The evaluator is domain-independent. It identifies relevant
    capabilities from the actual job information instead of
    relying on predefined technical or industry-specific criteria.

    Classification credits:

        clearly_demonstrated: 1.0
        partially_demonstrated: 0.5
        not_demonstrated: 0.0

    Evidence must be copied from the candidate's project section.

    The final numerical score is calculated in Python.
    """

    resume_projects = _to_text(resume_projects)

    if not resume_projects:
        return {
            "project_score": 0.0,
            "project_score_percentage": 0.0,
            "total_criteria": 0,
            "evaluation_details": [],
        }

    job_title = _to_text(job_title)
    job_description = _to_text(job_description)
    job_requirements = _to_text(job_requirements)

    if not any([
        job_title,
        job_description,
        job_requirements,
    ]):
        return {
            "project_score": None,
            "project_score_percentage": None,
            "total_criteria": 0,
            "evaluation_details": [],
        }

    # =========================================
    # DOMAIN-INDEPENDENT EVALUATION PROMPT
    # =========================================

    prompt = """
    You are a domain-independent resume project relevance evaluator
    used in a recruitment platform.

    Your task is to evaluate how well a candidate's projects
    demonstrate capabilities relevant to a particular job.

    IMPORTANT:

    You must adapt your evaluation to the actual job role.

    The job may belong to ANY professional domain, including
    but not limited to:

    - Software development and IT
    - Artificial intelligence and data
    - Marketing and advertising
    - Sales and business development
    - Human resources and recruitment
    - Finance and accounting
    - Graphic design and creative work
    - Customer service and support
    - Business operations and administration
    - Healthcare and life sciences
    - Education and training
    - Engineering and manufacturing
    - Hospitality and other professional fields

    These are examples of possible domains, not a fixed
    list of evaluation criteria.

    Never assume that the job is an IT or technical position.

    Do not apply software-development, AI/ML, programming,
    data-processing, or other technical criteria unless
    they are genuinely relevant to the supplied job.

    =========================================
    STEP 1: UNDERSTAND THE JOB
    =========================================

    Read the job title, description, and requirements.

    Identify the important capabilities that a successful
    candidate would need to perform this job.

    Consider relevant capabilities such as:

    - Job-specific responsibilities.
    - Practical activities and tasks.
    - Professional and domain knowledge.
    - Tools, methods, and processes.
    - Planning and organization.
    - Analysis and problem-solving.
    - Communication and collaboration.
    - Creativity and design.
    - Leadership and decision-making.
    - Customer, business, or operational activities.

    Only consider capabilities that are relevant to the
    actual job information.

    Do not automatically include all the examples above.

    =========================================
    STEP 2: IDENTIFY PROJECT CRITERIA
    =========================================

    Identify 3 to 6 distinct and meaningful criteria
    that can reasonably be demonstrated through projects.

    Select the most important project-related capabilities
    from the actual job requirements.

    Criteria must:

    1. Be relevant to the supplied job.
    2. Describe a meaningful capability or activity.
    3. Be specific enough to evaluate using project evidence.
    4. Represent distinct capabilities.
    5. Avoid repeating or overlapping the same capability.
    6. Reflect the actual responsibilities of the job.
    7. Be understandable and specific to the job domain.

    Do not invent requirements that are not supported
    by the job information.

    Do not create criteria simply to reach six if doing
    so would produce repetitive or irrelevant criteria.

    Do not split one capability into multiple criteria
    just because different tools, methods, or technologies
    were used.

    Evaluate tools and methods within the relevant
    capability whenever possible.

    =========================================
    STEP 3: EVALUATE ALL PROJECTS
    =========================================

    Evaluate all projects together against every identified
    criterion.

    A candidate may demonstrate a capability through
    multiple different projects.

    Consider the actual activities performed by the
    candidate, not just project titles or technology names.

    Use exactly one of these classifications:

    1. clearly_demonstrated

       Award when the project descriptions provide clear,
       direct evidence that the candidate performed the
       relevant capability.

       The evidence should sufficiently cover the important
       aspects of the criterion.

    2. partially_demonstrated

       Award when the projects provide genuine and relevant
       evidence of some aspects of the capability, but do
       not sufficiently demonstrate the complete requirement.

       Examples include:
       - Performing some but not all required activities.
       - Demonstrating a basic version of a more comprehensive
         responsibility.
       - Completing part of a relevant process.
       - Demonstrating a transferable capability without
         covering the full job-specific requirement.

       Do not award partial credit merely because the
       project description is short.

    3. not_demonstrated

       Award when the project descriptions provide no
       sufficient evidence of the capability.

       Do not assume the candidate performed an activity
       that is not mentioned.

    =========================================
    STEP 4: EVIDENCE REQUIREMENTS
    =========================================

    These rules are mandatory:

    1. Use only the supplied candidate project section
       as evidence.

    2. Do not use the candidate's general skills,
       employment history, education, or other resume
       sections as project evidence.

    3. Never invent activities, responsibilities,
       tools, technologies, achievements, or results.

    4. Every evidence quotation must be copied verbatim
       from the candidate's project section.

    5. Evidence must directly support the criterion.

    6. A project title or a tool name alone does not
       prove that the candidate performed an activity.

    7. Return evidence as an ARRAY of separate quotations.
       Each quotation must be an independently copied
       passage from the project section.

    8. Do not combine separate quotations into one sentence.

    9. If multiple projects support a criterion,
       include multiple quotations in the array.

    10. If no relevant evidence exists, return an empty
        evidence array and classify as not_demonstrated.

    11. If evidence is insufficient for full credit,
        explain exactly what is demonstrated and what
        remains unsupported.

    12. Keep explanations factual, concise, and specific.

    13. Do not award credit based on assumptions about
        what is normally involved in a particular project.

    14. Do not confuse mentioning a responsibility with
        actually demonstrating that it was performed.

    =========================================
    STEP 5: OUTPUT
    =========================================

    Return only valid JSON.

    Use this exact structure:

    {
        "evaluations": [
            {
                "criterion": "A distinct job-related capability",
                "classification": "clearly_demonstrated",
                "evidence": [
                    "First exact quotation from the project section",
                    "Second exact quotation from the project section"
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
    - Evidence must always be an array of strings.
    - Do not return a numerical score.
    - Do not include Markdown or text outside the JSON.
    """

    user_content = f"""
    JOB INFORMATION

    Job title:
    {job_title}

    Job description:
    {job_description}

    Job requirements:
    {job_requirements}


    CANDIDATE PROJECT SECTION

    {resume_projects}
    """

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
        max_completion_tokens=2500,
    )

    extracted = _extract_json(response)

    evaluations = extracted.get("evaluations")

    if not isinstance(evaluations, list):
        raise ValueError(
            "Project evaluator must return an evaluations list."
        )

    if not evaluations:
        return {
            "project_score": None,
            "project_score_percentage": None,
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

        if classification not in PROJECT_CREDITS:
            raise ValueError(
                f"Invalid project classification: {classification}"
            )

        if not isinstance(explanation, str):
            explanation = ""

        # =====================================
        # INDEPENDENT EVIDENCE VALIDATION
        # =====================================

        verified_quotes, rejected_quotes = _validate_evidence(
            evidence=evidence,
            resume_projects=resume_projects,
        )

        # Keep only evidence that actually exists in the
        # extracted project section.

        verified_evidence = "\n".join(verified_quotes)

        if not verified_quotes:

            classification = "not_demonstrated"

            verified_evidence = ""

            explanation = (
                "No verifiable evidence was found in the "
                "extracted project section."
            )

        elif rejected_quotes:

            # Preserve valid evidence, but make the removal
            # of unsupported quotations visible for auditing.

            explanation = (
                explanation.strip()
                + " Unverified evidence quotations were excluded."
            )

        credit = PROJECT_CREDITS[classification]

        evaluation_details.append({
            "criterion": criterion,
            "classification": classification,
            "credit": credit,
            "evidence": verified_evidence,
            "explanation": explanation.strip(),
        })

    if not evaluation_details:
        raise ValueError(
            "Project evaluator returned no valid evaluation criteria."
        )

    # =========================================
    # FINAL PROJECT SCORE
    # =========================================

    total_credit = sum(
        item["credit"]
        for item in evaluation_details
    )

    project_score = (
        total_credit / len(evaluation_details)
    )

    return {
        "project_score": project_score,
        "project_score_percentage": round(
            project_score * 100,
            2,
        ),
        "total_criteria": len(evaluation_details),
        "evaluation_details": evaluation_details,
    }
