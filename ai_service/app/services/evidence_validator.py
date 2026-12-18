
import re
import unicodedata


def normalize_evidence(text: str) -> str:
    """
    Normalize text for reliable evidence comparison.
    Handles case differences, line breaks and extra whitespace.
    """

    text = unicodedata.normalize("NFKC", text)
    text = text.casefold()
    text = re.sub(r"\s+", " ", text)

    return text.strip()


def verify_skill_evidence(
    resume_text: str,
    skill_evidence: list[dict],
) -> list[dict]:
    """
    Keep only skill evidence that can be found in the original
    resume text.

    The original evidence wording is preserved.
    """

    if not resume_text:
        return []

    normalized_resume = normalize_evidence(resume_text)

    verified_evidence = []
    seen = set()

    for item in skill_evidence:

        skill = item.get("skill")
        evidence = item.get("evidence")
        context = item.get("context", "other")

        if not isinstance(skill, str) or not isinstance(evidence, str):
            continue

        skill = skill.strip()
        evidence = evidence.strip()

        if not skill or not evidence:
            continue

        normalized_quote = normalize_evidence(evidence)

        # Reject evidence that does not appear in the original resume.
        if normalized_quote not in normalized_resume:
            continue

        # Avoid duplicate copies of the same skill and evidence.
        duplicate_key = (
            skill.casefold(),
            normalized_quote,
            context,
        )

        if duplicate_key in seen:
            continue

        seen.add(duplicate_key)

        verified_evidence.append({
            "skill": skill,
            "evidence": evidence,
            "context": context,
            "source_verified": True,
        })

    return verified_evidence
