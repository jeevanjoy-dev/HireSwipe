
import json
import re

from app.services.llm_service import generate_response
from app.services.llm_evidence_validator import validate_skill_evidence


# =========================================
# RESUME SECTION EXTRACTION
# =========================================

RESUME_SECTIONS = [
    "summary",
    "skills",
    "experience",
    "projects",
    "education",
    "certifications",
    "achievements",
    "publications",
    "languages",
    "interests",
]


SECTION_CONTEXT_MAP = {
    "summary": "summary",
    "skills": "skills",
    "experience": "experience",
    "projects": "project",
    "education": "education",
    "certifications": "certification",
    "achievements": "other",
    "publications": "other",
    "languages": "other",
    "interests": "other",
}


# =========================================
# LLM RESPONSE PARSING
# =========================================

def _extract_json(response):
    """Extract a JSON object from an LLM response."""

    if not response:
        raise ValueError("LLM returned an empty response.")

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
        return json.loads(response)

    except json.JSONDecodeError:
        pass

    start = response.find("{")
    end = response.rfind("}")

    if start != -1 and end > start:

        extracted = response[start:end + 1]

        try:
            return json.loads(extracted)

        except json.JSONDecodeError as exc:
            raise ValueError(
                "Could not parse JSON returned by the LLM."
            ) from exc

    raise ValueError(
        "LLM response did not contain valid JSON."
    )


# =========================================
# RESUME SECTION AND EMPLOYMENT EXTRACTION
# =========================================

def _extract_sections(resume_text):
    """
    Extract original resume sections and structured employment records.

    The original experience section remains a string.
    Individual employment positions are returned separately.
    """

    prompt = """
You are a resume document extraction system.

Extract the resume content into these sections:

- summary
- skills
- experience
- projects
- education
- certifications
- achievements
- publications
- languages
- interests

Additionally, extract individual employment records from the
experience section.

SECTION EXTRACTION RULES:

1. Extract information that actually appears in the resume.
2. Do not invent information.
3. Do not embellish or exaggerate the candidate's experience.
4. Preserve technical details, technologies, skill names,
   descriptions and relevant bullet points.
5. Preserve skill mentions even if they are brief.
6. Preserve skill mentions even if they appear in the summary,
   skills list, experience, projects, education or other sections.
7. Do not remove technical terms simply because they appear
   in an unusual section.
8. Do not move information from one section to another.
9. If a section is absent, return an empty string.
10. Contact information should not be included.
11. The experience field must preserve the original experience
    section as a single string.
12. Do not include academic or personal projects as employment.
13. Do not treat education, certifications or coursework as jobs.

EMPLOYMENT RECORD EXTRACTION RULES:

1. Create one record for each distinct employment position.
2. Include full-time jobs, part-time jobs, contract positions
   and internships when explicitly listed as employment.
3. Do not combine different positions into one record.
4. Do not omit a position because it appears unrelated to
   the candidate's target career.
5. Extract actual responsibilities and work activities.
6. Preserve the original meaning of responsibilities.
7. Extract technologies and tools only when explicitly mentioned
   in that employment record.
8. Do not infer technologies from job titles.
9. Do not infer responsibilities from job titles.
10. Do not include academic or personal projects as employment.
11. Preserve dates and duration exactly as written.
12. If a field is not available, return an empty string.
13. If no employment records are present, return an empty list.
14. Do not calculate employment duration from dates.
15. Do not calculate total years of experience.
16. Do not classify employment relevance.
17. Do not assign equivalence or relationship categories.
18. Do not decide whether an employment record is relevant
    to a particular job.

That analysis will happen in a separate matching stage.

Return only valid JSON.

OUTPUT FORMAT:

{
    "sections": {
        "summary": "",
        "skills": "",
        "experience": "",
        "projects": "",
        "education": "",
        "certifications": "",
        "achievements": "",
        "publications": "",
        "languages": "",
        "interests": ""
    },
    "experience_records": [
        {
            "job_title": "",
            "company": "",
            "start_date": "",
            "end_date": "",
            "duration": "",
            "responsibilities": [],
            "technologies": []
        }
    ]
}
"""

    response = generate_response(
        messages=[
            {
                "role": "system",
                "content": prompt,
            },
            {
                "role": "user",
                "content": resume_text,
            },
        ],
        response_format={"type": "json_object"},
        temperature=0.1,
        max_completion_tokens=4000,
    )

    extracted = _extract_json(response)

    if not isinstance(extracted, dict):
        raise ValueError(
            "Section extraction did not return a JSON object."
        )

    # Support the new nested response structure.
    raw_sections = extracted.get("sections")

    # Compatibility with the previous flat response structure.
    if not isinstance(raw_sections, dict):
        raw_sections = extracted

    sections = {}

    for section in RESUME_SECTIONS:

        value = raw_sections.get(section, "")

        if value is None:
            value = ""

        if not isinstance(value, str):
            value = str(value)

        sections[section] = value.strip()

    # =====================================
    # STRUCTURED EMPLOYMENT RECORDS
    # =====================================

    raw_records = extracted.get("experience_records", [])

    if not isinstance(raw_records, list):
        raise ValueError(
            "LLM experience_records output must be a list."
        )

    experience_records = []

    def clean_string(value):
        if isinstance(value, str):
            return value.strip()

        return ""

    for record in raw_records:

        if not isinstance(record, dict):
            continue

        responsibilities = record.get("responsibilities", [])
        technologies = record.get("technologies", [])

        if not isinstance(responsibilities, list):
            responsibilities = []

        if not isinstance(technologies, list):
            technologies = []

        cleaned_record = {
            "job_title": clean_string(
                record.get("job_title")
            ),

            "company": clean_string(
                record.get("company")
            ),

            "start_date": clean_string(
                record.get("start_date")
            ),

            "end_date": clean_string(
                record.get("end_date")
            ),

            "duration": clean_string(
                record.get("duration")
            ),

            "responsibilities": [
                item.strip()
                for item in responsibilities
                if isinstance(item, str) and item.strip()
            ],

            "technologies": [
                item.strip()
                for item in technologies
                if isinstance(item, str) and item.strip()
            ],
        }

        # Avoid completely empty employment records.
        if (
            cleaned_record["job_title"]
            or cleaned_record["company"]
            or cleaned_record["responsibilities"]
        ):
            experience_records.append(cleaned_record)

    return sections, experience_records


# =========================================
# OPEN-VOCABULARY SKILL EXTRACTION
# =========================================

def _extract_skills_by_section(sections):
    """
    Extract technical skill mentions from every resume section.

    Preserve every occurrence and its original section.
    This function does not judge positive or negative evidence.
    """

    prompt = """
You are an open-vocabulary technical skill extraction system.

Extract technical skills and technologies mentioned anywhere
in the supplied resume sections.

Do not use a predefined skill taxonomy.

Examples of technical skills include, but are not limited to:

Programming languages, frameworks, libraries, databases,
APIs, protocols, cloud technologies, development tools,
architectural patterns, platforms, technical methods
and other technical competencies.

These examples are NOT a fixed taxonomy.

RULES:

1. Extract technical skill mentions from ALL sections.

2. Include mentions from:

   - summary
   - skills
   - experience
   - projects
   - education
   - certifications
   - achievements
   - publications
   - languages
   - interests

3. Do not restrict skill extraction to the Skills section.

4. Do not restrict skills to Projects or Experience.

5. Extract a skill even if it is mentioned only once.

6. Extract a skill even if its evidence is only a short phrase
   or a standalone entry in the Skills section.

7. Extract skills even if the mention is negative,
   uncertain, aspirational or contextual.

   Do NOT judge whether the mention is positive or negative.
   The separate evidence validation stage will determine that.

8. Do not silently discard a skill based on your interpretation
   of the candidate's proficiency.

9. Extract technical skills only.

10. Do not extract generic soft skills, personality traits,
    communication abilities, teamwork, leadership or similar
    non-technical traits.

11. Do not invent skills based on job titles, degrees,
    project titles or general career assumptions.

12. Extract skills independently.

    Examples:

    Python and Django are separate skills.
    REST and FastAPI are separate skills.
    SQL and SQLite are separate skills.
    HTML and CSS are separate skills.
    React and JavaScript are separate skills.

13. Do not merge different skills.

14. Preserve the skill name as written in the resume.

15. For every extracted skill, collect ALL occurrences
    across ALL supplied resume sections.

16. A skill may appear in multiple sections.

17. Do not select only one occurrence when multiple
    occurrences exist.

18. Each evidence occurrence must contain:

    - context
    - text

19. Evidence text must be copied as a short verbatim phrase,
    sentence, bullet or entry from the resume.

20. Do not rewrite evidence to make it sound stronger.

21. Do not assign evidence to a different section.

22. Context must correspond to the section in which
    the evidence actually appears.

23. Use these context values:

    summary
    skills
    experience
    project
    education
    certification
    other

24. Mapping:

    summary -> summary

    skills -> skills

    experience -> experience

    projects -> project

    education -> education

    certifications -> certification

    achievements -> other

    publications -> other

    languages -> other

    interests -> other

25. If a skill appears in both the summary and skills section,
    return separate evidence entries for both sections.

26. If a skill appears multiple times in projects,
    preserve the distinct evidence occurrences.

27. Do not infer years of experience, proficiency,
    expertise or mastery.

28. Do not perform skill equivalence or canonicalization.

29. Do not perform positive/negative evidence classification.

30. Do not omit a skill simply because the evidence is brief.

31. Return only valid JSON.

OUTPUT FORMAT:

{
    "skills": [
        {
            "skill": "Python",
            "evidence": [
                {
                    "context": "summary",
                    "text": "Hands-on experience with Python"
                },
                {
                    "context": "skills",
                    "text": "Python"
                },
                {
                    "context": "project",
                    "text": "Developed an application using Python"
                }
            ]
        }
    ]
}
"""

    input_sections = {}

    for section, content in sections.items():

        if isinstance(content, str) and content.strip():
            input_sections[section] = content

    response = generate_response(
        messages=[
            {
                "role": "system",
                "content": prompt,
            },
            {
                "role": "user",
                "content": json.dumps(
                    input_sections,
                    ensure_ascii=False,
                ),
            },
        ],
        response_format={"type": "json_object"},
        temperature=0.1,
        max_completion_tokens=8000,
    )

    extracted = _extract_json(response)

    if not isinstance(extracted, dict):
        raise ValueError(
            "Skill extraction did not return a JSON object."
        )

    skills = extracted.get("skills", [])

    if not isinstance(skills, list):
        raise ValueError(
            "LLM skills output must be a list."
        )

    allowed_contexts = set(
        SECTION_CONTEXT_MAP.values()
    )

    cleaned_skills = []

    for item in skills:

        if not isinstance(item, dict):
            continue

        skill = item.get("skill")

        if not isinstance(skill, str):
            continue

        skill = skill.strip()

        if not skill:
            continue

        evidence_items = item.get("evidence", [])

        # Compatibility with previous formats.
        if isinstance(evidence_items, str):

            evidence_items = [
                {
                    "text": evidence_items,
                    "context": item.get("context"),
                }
            ]

        if not isinstance(evidence_items, list):
            continue

        cleaned_evidence = []

        for evidence_item in evidence_items:

            if not isinstance(evidence_item, dict):
                continue

            evidence_text = evidence_item.get("text")
            context = evidence_item.get("context")

            if evidence_text is None:
                evidence_text = evidence_item.get("evidence")

            if not isinstance(evidence_text, str):
                continue

            if not isinstance(context, str):
                continue

            evidence_text = evidence_text.strip()
            context = context.strip().lower()

            if not evidence_text:
                continue

            if context not in allowed_contexts:
                continue

            cleaned_entry = {
                "text": evidence_text,
                "context": context,
            }

            if cleaned_entry not in cleaned_evidence:
                cleaned_evidence.append(cleaned_entry)

        if not cleaned_evidence:
            continue

        cleaned_skills.append(
            {
                "skill": skill,
                "evidence": cleaned_evidence,
            }
        )

    return cleaned_skills


# =========================================
# GROUP SKILL EVIDENCE
# =========================================

def _group_skill_evidence(skill_evidence):
    """
    Group identical skill names.

    Preserve every distinct evidence occurrence
    and its original section.
    """

    grouped = {}

    for item in skill_evidence:

        skill = item.get("skill")

        evidence_items = item.get("evidence", [])

        if not skill:
            continue

        if isinstance(evidence_items, str):

            evidence_items = [
                {
                    "text": evidence_items,
                    "context": item.get("context"),
                }
            ]

        if not isinstance(evidence_items, list):
            continue

        key = skill.casefold().strip()

        if key not in grouped:

            grouped[key] = {
                "skill": skill.strip(),
                "evidence": [],
            }

        for evidence_item in evidence_items:

            if not isinstance(evidence_item, dict):
                continue

            text = evidence_item.get("text")
            context = evidence_item.get("context")

            if text is None:
                text = evidence_item.get("evidence")

            if not text or not context:
                continue

            cleaned_entry = {
                "text": str(text).strip(),
                "context": str(context).strip().lower(),
            }

            if cleaned_entry not in grouped[key]["evidence"]:
                grouped[key]["evidence"].append(cleaned_entry)

    return list(grouped.values())


# =========================================
# MAIN PIPELINE
# =========================================

def extract_resume_information(resume_text):
    """
    Complete LLM resume extraction pipeline.

    Pipeline:

        1. Extract resume sections.
        2. Extract structured employment records.
        3. Extract open-vocabulary technical skills.
        4. Preserve every skill occurrence and section.
        5. Group identical skill names.
        6. Validate the extracted evidence.

    Returns structured resume information.
    """

    if not isinstance(resume_text, str):
        raise TypeError(
            "resume_text must be a string."
        )

    resume_text = resume_text.strip()

    if not resume_text:
        raise ValueError(
            "Resume text cannot be empty."
        )

    # Stage 1: Extract resume sections and employment records.
    sections, experience_records = _extract_sections(
        resume_text
    )

    # Stage 2: Extract skill occurrences.
    extracted_skill_evidence = (
        _extract_skills_by_section(
            sections
        )
    )

    # Stage 3: Group identical skill names.
    grouped_skill_evidence = (
        _group_skill_evidence(
            extracted_skill_evidence
        )
    )

    # Stage 4: Evidence validation.
    validation_results = (
        validate_skill_evidence(
            grouped_skill_evidence,
            sections=sections,
        )
    )

    return {
        "sections": sections,

        "experience_records": experience_records,

        "skill_evidence": grouped_skill_evidence,

        "rejected_evidence": (
            validation_results.get(
                "rejected_evidence",
                [],
            )
        ),

        "validation_results": validation_results,
    }
