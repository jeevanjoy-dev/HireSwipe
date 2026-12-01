
import pytest

from app.services import llm_evidence_validator as validator


# =========================================
# 1. POSITIVE EVIDENCE
# =========================================

def test_positive_project_evidence_is_supported():

    skill_evidence = [
        {
            "skill": "Django",
            "evidence": [
                {
                    "text": "Developed a web application using Django",
                    "context": "projects",
                }
            ],
        }
    ]

    result = validator.validate_skill_evidence(
        skill_evidence
    )

    assert len(result["supported_skills"]) == 1
    assert result["supported_skills"][0]["skill"] == "Django"
    assert len(result["unsupported_skills"]) == 0


def test_positive_summary_evidence_is_supported():

    skill_evidence = [
        {
            "skill": "Python",
            "evidence": [
                {
                    "text": "Python developer with backend experience",
                    "context": "summary",
                }
            ],
        }
    ]

    result = validator.validate_skill_evidence(
        skill_evidence
    )

    assert len(result["supported_skills"]) == 1
    assert result["supported_skills"][0]["skill"] == "Python"


def test_positive_skills_section_evidence_is_supported():

    skill_evidence = [
        {
            "skill": "HTML",
            "evidence": [
                {
                    "text": "HTML, CSS, JavaScript",
                    "context": "skills",
                }
            ],
        }
    ]

    result = validator.validate_skill_evidence(
        skill_evidence
    )

    assert len(result["supported_skills"]) == 1


# =========================================
# 2. NEGATIVE EVIDENCE
# =========================================

def test_explicit_negative_evidence_is_unsupported():

    skill_evidence = [
        {
            "skill": "Docker",
            "evidence": [
                {
                    "text": "No experience with Docker",
                    "context": "summary",
                }
            ],
        }
    ]

    result = validator.validate_skill_evidence(
        skill_evidence
    )

    assert len(result["supported_skills"]) == 0
    assert len(result["unsupported_skills"]) == 1

    assert (
        result["unsupported_skills"][0]["skill"]
        == "Docker"
    )


# =========================================
# 3. POSITIVE EVIDENCE OVERRIDES NEGATIVE
# =========================================

def test_positive_evidence_overrides_negative_evidence():

    skill_evidence = [
        {
            "skill": "Python",
            "evidence": [
                {
                    "text": "No experience with Python",
                    "context": "summary",
                },
                {
                    "text": "Developed applications using Python",
                    "context": "projects",
                },
            ],
        }
    ]

    result = validator.validate_skill_evidence(
        skill_evidence
    )

    assert len(result["supported_skills"]) == 1
    assert len(result["unsupported_skills"]) == 0

    assert (
        result["supported_skills"][0]["skill"]
        == "Python"
    )


# =========================================
# 4. EMPTY EVIDENCE
# =========================================

def test_empty_evidence_is_unsupported():

    skill_evidence = [
        {
            "skill": "Docker",
            "evidence": [
                {
                    "text": "",
                    "context": "projects",
                }
            ],
        }
    ]

    result = validator.validate_skill_evidence(
        skill_evidence
    )

    assert len(result["supported_skills"]) == 0
    assert len(result["unsupported_skills"]) == 1


# =========================================
# 5. CONTEXT NORMALIZATION
# =========================================

def test_context_alias_is_normalized():

    skill_evidence = [
        {
            "skill": "Django",
            "evidence": [
                {
                    "text": "Built applications using Django",
                    "context": "project",
                }
            ],
        }
    ]

    result = validator.validate_skill_evidence(
        skill_evidence
    )

    assert len(result["supported_skills"]) == 1

    assert (
        "projects"
        in result["supported_skills"][0]["contexts"]
    )


# =========================================
# 6. DUPLICATE EVIDENCE CONSOLIDATION
# =========================================

def test_duplicate_skill_evidence_is_consolidated():

    skill_evidence = [
        {
            "skill": "Python",
            "evidence": [
                {
                    "text": "Python",
                    "context": "skills",
                },
                {
                    "text": "Developed applications using Python",
                    "context": "projects",
                },
            ],
        }
    ]

    result = validator.validate_skill_evidence(
        skill_evidence
    )

    assert len(result["supported_skills"]) == 1

    assert (
        result["supported_skills"][0]["skill"]
        == "Python"
    )

    assert len(
        result["supported_skills"][0]["evidence"]
    ) == 2



def test_explicit_negative_skill_evidence_is_not_supported():

    skill_evidence = [
        {
            "skill": "Docker",
            "evidence": [
                {
                    "text": "No experience with Docker",
                    "context": "summary",
                }
            ],
        }
    ]

    result = validator.validate_skill_evidence(
        skill_evidence
    )

    assert len(result["supported_skills"]) == 0
    assert len(result["unsupported_skills"]) == 1

    assert (
        result["unsupported_skills"][0]["skill"]
        == "Docker"
    )


def test_positive_evidence_overrides_negative_evidence():

    skill_evidence = [
        {
            "skill": "Docker",
            "evidence": [
                {
                    "text": "No experience with Docker",
                    "context": "summary",
                },
                {
                    "text": (
                        "Used Docker to containerize the application"
                    ),
                    "context": "projects",
                },
            ],
        }
    ]

    result = validator.validate_skill_evidence(
        skill_evidence
    )

    assert len(result["supported_skills"]) == 1
    assert len(result["unsupported_skills"]) == 0

    assert (
        result["supported_skills"][0]["skill"]
        == "Docker"
    )
