
import re
import json
from typing import Dict, List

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
    """
    Detect negation shortly before a text mention.

    Checks the five preceding words.
    """

    preceding_text = text[:start]
    words = preceding_text.split()
    context = " ".join(words[-5:])

    return bool(NEGATION_PATTERN.search(context))


def is_negative_statement(sentence: str) -> bool:
    """
    Conservative sentence-level negation check.
    """

    return bool(
        NEGATION_PATTERN.search(sentence)
    )


# =========================================
# GENERIC TEXT PREPROCESSING
# =========================================

def preprocess_text(text: str) -> str:
    """
    Basic text normalization.

    This function does not depend on any skill taxonomy.
    """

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


# =========================================
# OPEN-VOCABULARY SKILL EXTRACTION
# =========================================

SKILL_EXTRACTION_PROMPT = """
You are an expert skill extraction system.

Extract skills, technologies, tools, frameworks, methods,
technical concepts and relevant professional competencies
explicitly mentioned or clearly demonstrated in the text.

IMPORTANT RULES:

1. Do not use a predefined skill vocabulary.
2. Discover skill names directly from the supplied text.
3. Preserve the original skill terminology when possible.
4. Do not invent skills that are not supported by the text.
5. Do not infer a skill merely because another skill is related.
6. Exclude personality traits and generic soft skills such as
   teamwork, communication and leadership.
7. Include technologies, programming languages, frameworks,
   libraries, databases, tools, technical concepts and methods.
8. Recognize skills expressed through abbreviations, terminology,
   or descriptive phrases.
9. Do not merge different skills during extraction.
   Semantic canonicalization will be handled separately.
10. Exclude skills negated in the text.
11. Avoid duplicate skill entries.
12. Return valid JSON only.

Required JSON format:

{
    "skills": [
        "skill name",
        "skill name"
    ]
}

TEXT:

{text}
"""


def _parse_skill_response(response) -> List[str]:
    """
    Parse the LLM response into a list of skill names.
    """

    if isinstance(response, dict):
        data = response

    else:
        response_text = str(response).strip()

        # Remove Markdown code fences if present.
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

        data = json.loads(response_text)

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

    # Remove exact duplicates while preserving order.
    return list(dict.fromkeys(cleaned_skills))


def extract_skills(text: str) -> List[str]:
    """
    Extract skills from arbitrary text using an LLM.

    This is open-vocabulary extraction.
    It does not depend on SKILL_TAXONOMY,
    predefined aliases or curated skill profiles.
    """

    if not text or not text.strip():
        return []

    prompt = SKILL_EXTRACTION_PROMPT.replace(
    "{text}",
    text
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

def extract_skills_by_category(text: str) -> Dict[str, List[str]]:
    """
    Temporary compatibility function.

    The previous taxonomy-based category structure is removed.
    Extracted skills are returned under a neutral key.

    This function is retained temporarily so existing modules
    can be transitioned without immediately breaking imports.
    """

    skills = extract_skills(text)

    if not skills:
        return {}

    return {
        "extracted": skills
    }
