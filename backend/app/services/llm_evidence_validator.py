
import re
from collections import defaultdict


# =========================================================
# TEXT NORMALIZATION
# =========================================================

def _normalize_context(context):
    context = str(context or "").strip().lower()

    aliases = {
        "project": "projects",
        "work": "experience",
        "employment": "experience",
        "technical skills": "skills",
        "skill": "skills",
        "certification": "certifications",
    }

    return aliases.get(context, context or "other")


def _normalize_text(text):
    return re.sub(
        r"\s+",
        " ",
        str(text or ""),
    ).strip().lower()


def _normalize_skill(skill):
    return _normalize_text(skill)


# =========================================================
# NEGATIVE MENTION DETECTION
# =========================================================

NEGATIVE_PATTERNS = [
    r"\bno experience\b",
    r"\bno knowledge\b",
    r"\bnot familiar\b",
    r"\bnever used\b",
    r"\bnot used\b",
    r"\bdon't know\b",
    r"\bdo not know\b",
    r"\bnot proficient\b",
    r"\bnot skilled\b",
    r"\bunable to use\b",
    r"\black of experience\b",
    r"\blacks experience\b",
    r"\bno practical experience\b",
    r"\bpoor knowledge\b",
    r"\blimited knowledge\b",
    r"\blimited experience\b",
]


def _is_negative_evidence(text):
    text = _normalize_text(text)

    return any(
        re.search(pattern, text)
        for pattern in NEGATIVE_PATTERNS
    )


# =========================================================
# EVIDENCE FLATTENING
# =========================================================

def _flatten_skill_evidence(skill_evidence):

    flattened = []

    if not isinstance(skill_evidence, list):
        return flattened

    for item in skill_evidence:

        if not isinstance(item, dict):
            continue

        skill = item.get("skill")

        if not skill:
            continue

        evidence_items = item.get("evidence", [])

        if isinstance(evidence_items, str):

            evidence_items = [
                {
                    "text": evidence_items,
                    "context": item.get("context", "other"),
                }
            ]

        if not isinstance(evidence_items, list):
            evidence_items = []

        for evidence_item in evidence_items:

            if isinstance(evidence_item, str):

                evidence_item = {
                    "text": evidence_item,
                    "context": item.get("context", "other"),
                }

            if not isinstance(evidence_item, dict):
                continue

            text = evidence_item.get("text", "")

            if text is None:
                text = evidence_item.get("evidence", "")

            context = evidence_item.get(
                "context",
                item.get("context", "other"),
            )

            flattened.append({
                "skill": str(skill).strip(),
                "evidence": str(text).strip(),
                "context": _normalize_context(context),
            })

    return flattened


# =========================================================
# RESUME TEXT SEARCH
# =========================================================

def _get_all_resume_text(sections):

    if not isinstance(sections, dict):
        return ""

    text_parts = []

    for content in sections.values():

        if isinstance(content, list):
            content = " ".join(str(item) for item in content)

        if isinstance(content, str) and content.strip():
            text_parts.append(content)

    return "\n".join(text_parts)


def _skill_mentioned_in_text(skill, text):

    text = _normalize_text(text)
    skill = _normalize_text(skill)

    if not skill or not text:
        return False

    # Literal normalized matching.
    if skill in text:
        return True

    # Match punctuation variations such as:
    # REST API / REST APIs
    # C++ / C++
    # Node.js / Node JS
    normalized_skill = re.escape(skill)

    normalized_skill = normalized_skill.replace(
        r"\ ",
        r"\s+",
    )

    pattern = r"(?<!\w)" + normalized_skill + r"(?!\w)"

    return bool(
        re.search(pattern, text)
    )


# =========================================================
# SKILL-SPECIFIC VALIDATION
# =========================================================

def verify_against_sections(flattened, sections):

    results = []

    for item in flattened:

        skill = item["skill"]
        evidence = item["evidence"]
        context = item["context"]

        result = {
            "skill": skill,
            "evidence": evidence,
            "context": context,
        }

        # Evaluate the evidence associated with THIS skill.
        # Do not inspect an entire section and apply its
        # negative statement to unrelated skills.

        if _is_negative_evidence(evidence):

            result["status"] = "unsupported"
            result["reason"] = (
                "Negative evidence associated with this skill."
            )

        elif evidence.strip():

            result["status"] = "supported"
            result["reason"] = (
                "Positive mention associated with this skill."
            )

        else:

            result["status"] = "unsupported"
            result["reason"] = (
                "No evidence text was provided."
            )

        results.append(result)

    return results


# =========================================================
# CONSOLIDATION
# =========================================================

def _consolidate_results(results):

    grouped = defaultdict(list)

    for result in results:

        skill = result.get("skill", "").strip()

        if not skill:
            continue

        grouped[_normalize_skill(skill)].append(result)

    supported_skills = []
    unsupported_skills = []
    all_results = []

    for normalized_skill, items in grouped.items():

        skill_name = items[0]["skill"]

        positive_items = [
            item for item in items
            if item.get("status") == "supported"
        ]

        negative_items = [
            item for item in items
            if item.get("status") == "unsupported"
        ]

        # Positive evidence wins if a skill has both
        # positive and negative mentions.
        if positive_items:

            consolidated_evidence = []

            for item in positive_items:

                evidence_entry = {
                    "text": item.get("evidence", ""),
                    "context": item.get("context", ""),
                }

                if evidence_entry not in consolidated_evidence:
                    consolidated_evidence.append(
                        evidence_entry
                    )

            contexts = list(dict.fromkeys(
                item.get("context", "")
                for item in positive_items
            ))

            supported_skills.append({
                "skill": skill_name,
                "evidence": consolidated_evidence,
                "contexts": contexts,
                "original_skill_names": [],
            })

            all_results.extend(positive_items)
            continue

        # A skill is unsupported when all its evidence
        # is classified as negative.
        unsupported_skills.append({
            "skill": skill_name,
            "evidence": [
                item.get("evidence", "")
                for item in negative_items
            ],
            "contexts": list(dict.fromkeys(
                item.get("context", "")
                for item in negative_items
            )),
            "reason": "Negative evidence.",
        })

        all_results.extend(negative_items)

    return {
        "supported_skills": supported_skills,
        "unsupported_skills": unsupported_skills,
        "all_results": all_results,
    }


# =========================================================
# MAIN VALIDATION FUNCTION
# =========================================================

def validate_skill_evidence(skill_evidence, sections=None):

    sections = sections or {}

    flattened = _flatten_skill_evidence(
        skill_evidence
    )

    verified_results = verify_against_sections(
        flattened,
        sections,
    )

    consolidated = _consolidate_results(
        verified_results
    )

    rejected_evidence = [
        result for result in verified_results
        if result.get("status") != "supported"
    ]

    return {
        "supported_skills": (
            consolidated["supported_skills"]
        ),

        "unsupported_skills": (
            consolidated["unsupported_skills"]
        ),

        "rejected_evidence": rejected_evidence,

        "all_results": (
            consolidated["all_results"]
        ),
    }
