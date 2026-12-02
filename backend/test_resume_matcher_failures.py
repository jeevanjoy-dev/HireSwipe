
import pytest
from types import SimpleNamespace
from unittest.mock import patch

from app.services import resume_matcher


# =========================================
# SHARED TEST DATA
# =========================================

def make_test_inputs():

    resume_sections = {
        "skills": "Django",
        "experience": "Worked in logistics operations.",
        "projects": "Developed a backend application using Django.",
    }

    job = SimpleNamespace(
        id=101,
        title="Python Backend Developer",
        description="Develop backend applications using FastAPI.",
        requirements="FastAPI",
        experience_min=0,
        experience_max=2,
    )

    validated_skill_evidence = {
        "supported_skills": [
            {"skill": "Django"}
        ]
    }

    job_skills = ["FastAPI"]

    return (
        resume_sections,
        job,
        validated_skill_evidence,
        job_skills,
    )


def run_matching():

    (
        resume_sections,
        job,
        validated_skill_evidence,
        job_skills,
    ) = make_test_inputs()

    return resume_matcher.calculate_job_match(
        resume_sections=resume_sections,
        job=job,
        validated_skill_evidence=validated_skill_evidence,
        job_skills=job_skills,
    )


# =========================================
# 1. LLM TIMEOUT PROPAGATION
# =========================================

def test_llm_timeout_propagates_to_resume_matcher():

    with patch.object(
        resume_matcher,
        "match_skill_pairs",
        side_effect=TimeoutError(
            "Groq request timed out"
        ),
    ):

        with pytest.raises(
            TimeoutError,
            match="Groq request timed out",
        ):

            run_matching()


# =========================================
# 2. LLM API FAILURE PROPAGATION
# =========================================

def test_llm_api_error_propagates_to_resume_matcher():

    with patch.object(
        resume_matcher,
        "match_skill_pairs",
        side_effect=RuntimeError(
            "Groq API unavailable"
        ),
    ):

        with pytest.raises(
            RuntimeError,
            match="Groq API unavailable",
        ):

            run_matching()


# =========================================
# 3. INVALID LLM RESPONSE PROPAGATION
# =========================================

def test_invalid_llm_response_propagates_to_resume_matcher():

    with patch.object(
        resume_matcher,
        "match_skill_pairs",
        side_effect=ValueError(
            "Invalid JSON response"
        ),
    ):

        with pytest.raises(
            ValueError,
            match="Invalid JSON response",
        ):

            run_matching()
