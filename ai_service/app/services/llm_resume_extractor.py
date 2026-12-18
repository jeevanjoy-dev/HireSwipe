
import json
import re

from app.services.llm_service import generate_response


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

    Skill extraction is intentionally excluded.
    It is handled separately by skill_extractor.py.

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
5. Preserve the original meaning and wording as much as possible.
6. Do not move information from one section to another.
7. If a section is absent, return an empty string.
8. Contact information should not be included.
9. The experience field must preserve the original experience
   section as a single string.
10. Do not include academic or personal projects as employment.
11. Do not treat education, certifications or coursework as jobs.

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

IMPORTANT:

This stage only extracts resume sections and employment records.

Do not perform separate skill extraction.
Do not create a list of validated skills.
Do not classify skill evidence.

Skill extraction and evidence validation are handled
by a separate service.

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

    # Support nested response structure.
    raw_sections = extracted.get("sections")

    # Compatibility with previous flat response structure.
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
# MAIN PIPELINE
# =========================================

def extract_resume_information(resume_text):
    """
    Extract resume sections and structured employment records.

    Pipeline:

        1. Extract resume sections.
        2. Extract structured employment records.

    Skill extraction is handled separately by skill_extractor.py.

    Returns:
        {
            "sections": {...},
            "experience_records": [...]
        }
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

    sections, experience_records = _extract_sections(
        resume_text
    )

    return {
        "sections": sections,
        "experience_records": experience_records,
    }
