
import re
import json
from typing import Dict, List, Any

from app.services.llm_service import generate_response


# =========================================
# GENERIC NEGATION DETECTION
# =========================================

NEGATION_PATTERN = re.compile(
    r"\b(?:"
    r"no|not|never|without|"
    r"lack|lacks|lacking|"
    r"haven't|hasn't|hadn't|"
    r"don't|doesn't|didn't|"
    r"cannot|can't|"
    r"unable to|"
    r"unfamiliar with"
    r")\b",
    re.IGNORECASE,
)


def is_negated(text: str, start: int) -> bool:
    preceding_text = text[:start]
    words = preceding_text.split()
    context = " ".join(words[-5:])

    return bool(NEGATION_PATTERN.search(context))


def is_negative_statement(sentence: str) -> bool:
    return bool(NEGATION_PATTERN.search(sentence))


# =========================================
# GENERIC TEXT PREPROCESSING
# =========================================

def preprocess_text(text: str) -> str:
    if not text:
        return ""

    text = text.lower()

    text = re.sub(
        r"[^a-z0-9+#./\s-]",
        " ",
        text,
    )

    text = re.sub(
        r"\s+",
        " ",
        text,
    )

    return text.strip()


def _normalize_for_comparison(text: str) -> str:
    """
    Normalize whitespace and case for evidence comparison.
    Preserve the original text separately.
    """

    return re.sub(
        r"\s+",
        " ",
        str(text).strip()
    ).casefold()


# =========================================
# WHOLE-RESUME SKILL EXTRACTION
# =========================================

RESUME_SKILL_EXTRACTION_PROMPT = """
You are an expert resume skill identification system.

Analyse ALL the supplied resume sections and identify skills,
technologies, tools, methods and relevant professional
competencies that are explicitly mentioned or clearly
demonstrated through actual activities.

The resume may contain sections such as:
- Summary
- Skills
- Experience
- Work History
- Projects
- Education
- Certifications
- Achievements
- Publications
- Other sections

IMPORTANT RULES:

1. Analyse every supplied section, not only the Skills section.

2. Extract skills explicitly listed by the candidate.

3. Also identify skills demonstrated through actual activities.

   Example:
   "Reviewed applications and shortlisted candidates."

   Possible skills:
   - Candidate Screening
   - Recruitment

4. Do not infer skills from job titles alone.

5. Do not infer software proficiency merely because a tool
   is mentioned.

6. A skill must have supporting evidence in the supplied text.

7. Preserve the original section name containing the evidence.

8. Return a short, exact supporting quote from that section.

9. Do not invent or rewrite evidence quotes.

10. Do not extract generic personality traits or unsupported
    soft skills.

11. Do not merge different skills during extraction.

12. Do not extract skills from negated statements.

13. Avoid duplicate skills. If a skill appears in multiple
    sections, return the strongest supporting evidence.

14. Do not assume that a skill is demonstrated merely because
    it is associated with the candidate's job title.

15. Return valid JSON only.

REQUIRED JSON FORMAT:

{
    "skills": [
        {
            "skill": "Candidate Screening",
            "source_section": "experience",
            "evidence": "Reviewed applications and shortlisted candidates."
        }
    ]
}

RESUME SECTIONS:

{text}
"""


def _parse_json_response(response) -> Dict[str, Any]:
    """
    Parse an LLM response into a JSON dictionary.
    """

    if isinstance(response, dict):
        return response

    response_text = str(response).strip()

    response_text = re.sub(
        r"^```(?:json)?\s*",
        "",
        response_text,
        flags=re.IGNORECASE,
    )

    response_text = re.sub(
        r"\s*```$",
        "",
        response_text,
    )

    return json.loads(response_text)


def _prepare_resume_sections(
    resume_sections: Dict[str, Any]
) -> Dict[str, str]:
    """
    Prepare all extracted resume sections.

    Preserves original section names.
    Excludes structured metadata such as experience_records.
    """

    prepared = {}

    if not isinstance(resume_sections, dict):
        return prepared

    for section_name, content in resume_sections.items():

        if not isinstance(section_name, str):
            continue

        if section_name.casefold() == "experience_records":
            continue

        if isinstance(content, str):
            section_text = content.strip()

        elif isinstance(content, list):
            section_text = "\n".join(
                str(item).strip()
                for item in content
                if item is not None and str(item).strip()
            )

        else:
            continue

        if section_text:
            prepared[section_name] = section_text

    return prepared


def _format_resume_sections(
    resume_sections: Dict[str, str]
) -> str:
    """
    Format sections for the LLM while preserving section names.
    """

    formatted = []

    for section_name, content in resume_sections.items():

        formatted.append(
            f"--- {section_name} ---\n{content}"
        )

    return "\n\n".join(formatted)


def _validate_skill_evidence(
    skill: str,
    source_section: str,
    evidence: str,
    resume_sections: Dict[str, str],
) -> bool:
    """
    Validate that the skill evidence is present in its
    claimed original resume section.

    This validates evidence provenance, not whether the
    skill is semantically correct.
    """

    if not skill or not source_section or not evidence:
        return False

    original_section = resume_sections.get(source_section)

    if original_section is None:
        # Try case-insensitive section-name lookup.
        matching_section = next(
            (
                value
                for name, value in resume_sections.items()
                if name.casefold() == source_section.casefold()
            ),
            None,
        )

        original_section = matching_section

    if not original_section:
        return False

    normalized_evidence = _normalize_for_comparison(evidence)
    normalized_section = _normalize_for_comparison(original_section)

    if not normalized_evidence:
        return False

    if normalized_evidence not in normalized_section:
        return False

    # Reject evidence that is itself a negative statement.
    if is_negative_statement(evidence):
        return False

    return True


def extract_skill_evidence_from_resume(
    resume_sections: Dict[str, Any]
) -> List[Dict[str, str]]:
    """
    Extract skills from the entire extracted resume.

    Returns only skills with evidence quotes that can be
    verified against their original resume sections.

    Output:
    [
        {
            "skill": "Candidate Screening",
            "source_section": "experience",
            "evidence": "Reviewed applications and shortlisted candidates."
        }
    ]
    """

    prepared_sections = _prepare_resume_sections(resume_sections)

    if not prepared_sections:
        return []

    formatted_resume = _format_resume_sections(
        prepared_sections
    )

    prompt = RESUME_SKILL_EXTRACTION_PROMPT.replace(
        "{text}",
        formatted_resume,
    )

    messages = [
        {
            "role": "user",
            "content": prompt,
        }
    ]

    try:

        response = generate_response(
            messages=messages,
            temperature=0,
            max_completion_tokens=2048,
        )

        data = _parse_json_response(response)

        extracted_skills = data.get("skills", [])

        if not isinstance(extracted_skills, list):
            return []

        validated_skills = []
        seen_skills = set()

        for item in extracted_skills:

            if not isinstance(item, dict):
                continue

            skill = item.get("skill")
            source_section = item.get("source_section")
            evidence = item.get("evidence")

            if not all(
                isinstance(value, str) and value.strip()
                for value in (skill, source_section, evidence)
            ):
                continue

            skill = skill.strip()
            source_section = source_section.strip()
            evidence = evidence.strip()

            normalized_skill = preprocess_text(skill)

            if not normalized_skill:
                continue

            if normalized_skill in seen_skills:
                continue

            if not _validate_skill_evidence(
                skill=skill,
                source_section=source_section,
                evidence=evidence,
                resume_sections=prepared_sections,
            ):
                continue

            validated_skills.append(
                {
                    "skill": skill,
                    "source_section": source_section,
                    "evidence": evidence,
                    "status": "supported",
                }
            )

            seen_skills.add(normalized_skill)

        return validated_skills

    except Exception as exc:

        print(
            f"Whole-resume skill extraction failed: {exc}"
        )

        return []


# =========================================
# BACKWARD-COMPATIBLE SKILL EXTRACTION
# =========================================

SKILL_EXTRACTION_PROMPT = """
You are an expert skill extraction system.

Extract skills, technologies, tools, frameworks, methods,
technical concepts and relevant professional competencies
explicitly mentioned or clearly demonstrated in the text.

RULES:

1. Do not use a predefined skill vocabulary.
2. Preserve original skill terminology where possible.
3. Do not invent unsupported skills.
4. Exclude generic personality traits.
5. Exclude negated skills.
6. Avoid duplicates.
7. Return valid JSON only.

Required JSON:

{
    "skills": [
        "skill name"
    ]
}

TEXT:

{text}
"""


def _parse_skill_response(response) -> List[str]:
    data = _parse_json_response(response)

    skills = data.get("skills", [])

    if not isinstance(skills, list):
        return []

    cleaned_skills = []

    for skill in skills:

        if not isinstance(skill, str):
            continue

        skill = skill.strip()

        if skill:
            cleaned_skills.append(skill)

    return list(dict.fromkeys(cleaned_skills))


def extract_skills(text: str) -> List[str]:
    """
    Backward-compatible single-text extraction function.

    Existing callers can continue using this function.
    """

    if not text or not text.strip():
        return []

    prompt = SKILL_EXTRACTION_PROMPT.replace(
        "{text}",
        text,
    )

    messages = [
        {
            "role": "user",
            "content": prompt,
        }
    ]

    try:

        response = generate_response(
            messages=messages,
            temperature=0,
            max_completion_tokens=2048,
        )

        return _parse_skill_response(response)

    except Exception as exc:

        print(
            f"Open-vocabulary skill extraction failed: {exc}"
        )

        return []


# =========================================
# COMPATIBILITY FUNCTION
# =========================================

def extract_skills_by_category(
    text: str
) -> Dict[str, List[str]]:
    """
    Temporary compatibility function.
    """

    skills = extract_skills(text)

    if not skills:
        return {}

    return {
        "extracted": skills
    }
