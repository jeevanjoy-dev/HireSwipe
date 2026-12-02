import numpy as np
import pytest

from unittest.mock import patch

from app.services import semantic_skill_matcher as matcher


# =========================================
# 1. SKILL NORMALIZATION TESTS
# =========================================

def test_normalize_skill():

    assert matcher._normalize_skill(
        " REST-API "
    ) == "rest api"


def test_clean_skill_list_removes_duplicates():

    skills = [
        "Python",
        "python",
        "Django",
        "FastAPI",
        "",
    ]

    result = matcher._clean_skill_list(skills)

    assert result == [
        "Python",
        "Django",
        "FastAPI",
    ]


# =========================================
# 2. CANDIDATE RETRIEVAL TEST
# =========================================

def test_retrieve_candidate_pairs():

    class FakeModel:

     def encode(
        self,
        skills,
        normalize_embeddings=True,
        convert_to_numpy=True,
    ):

        embeddings = {
            "Python": [1.0, 0.0],
            "Django": [0.8, 0.6],
            "FastAPI": [0.7, 0.7],
        }

        return np.array(
            [
                embeddings[skill]
                for skill in skills
            ],
            dtype=float,
        )

    with patch.object(
        matcher,
        "get_sentence_model",
        return_value=FakeModel(),
    ):

        result = matcher._retrieve_candidate_pairs(
            ["Python"],
            ["Django", "FastAPI"],
        )

    assert len(result) == 2

    assert result[0]["resume_skill"] == "Python"

    assert result[0]["job_skill"] == "Django"

    assert result[0]["similarity"] >= (
        matcher.SEMANTIC_CANDIDATE_THRESHOLD
    )


# =========================================
# 3. LLM RESPONSE VALIDATION
# =========================================

def test_valid_relationship_decisions():

    candidate_pairs = [
        {
            "resume_skill": "SQLite",
            "job_skill": "SQLAlchemy",
            "similarity": 0.70,
        }
    ]

    response = {
        "decisions": [
            {
                "pair_id": 0,
                "relationship": "partially_related",
                "explanation": (
                    "Both are related to database development."
                ),
            }
        ]
    }

    result = matcher._validate_decisions(
        response,
        candidate_pairs,
    )

    assert len(result) == 1

    assert result[0]["relationship"] == (
        "partially_related"
    )


def test_invalid_relationship_is_rejected():

    candidate_pairs = [
        {
            "resume_skill": "Python",
            "job_skill": "Django",
            "similarity": 0.80,
        }
    ]

    response = {
        "decisions": [
            {
                "pair_id": 0,
                "relationship": "perfect_match",
                "explanation": "Invalid category",
            }
        ]
    }

    result = matcher._validate_decisions(
        response,
        candidate_pairs,
    )

    assert result == []


def test_duplicate_pair_ids_are_rejected():

    candidate_pairs = [
        {
            "resume_skill": "Python",
            "job_skill": "Django",
            "similarity": 0.80,
        }
    ]

    response = {
        "decisions": [
            {
                "pair_id": 0,
                "relationship": "strongly_related",
                "explanation": "First decision",
            },
            {
                "pair_id": 0,
                "relationship": "unrelated",
                "explanation": "Duplicate decision",
            },
        ]
    }

    result = matcher._validate_decisions(
        response,
        candidate_pairs,
    )

    assert len(result) == 1

    assert result[0]["relationship"] == (
        "strongly_related"
    )


# =========================================
# 4. JSON PARSING TESTS
# =========================================

def test_parse_valid_json():

    response = """
    {
        "decisions": [
            {
                "pair_id": 0,
                "relationship": "equivalent",
                "explanation": "Same capability"
            }
        ]
    }
    """

    result = matcher._parse_json_response(response)

    assert result["decisions"][0]["relationship"] == (
        "equivalent"
    )


def test_invalid_json_raises_error():

    response = "{ invalid json"

    with pytest.raises(ValueError):

        matcher._parse_json_response(response)


# =========================================
# 5. COMPLETE SEMANTIC MATCHING PIPELINE
# =========================================

def test_match_skill_pairs_successful_pipeline():

    candidate_pairs = [
        {
            "resume_skill": "SQLite",
            "job_skill": "PostgreSQL",
            "similarity": 0.75,
        }
    ]

    llm_response = """
    {
        "decisions": [
            {
                "pair_id": 0,
                "relationship": "partially_related",
                "explanation": "Both are relational databases."
            }
        ]
    }
    """

    with patch.object(
        matcher,
        "_retrieve_candidate_pairs",
        return_value=candidate_pairs,
    ) as mock_retrieval:

        with patch.object(
            matcher,
            "generate_response",
            return_value=llm_response,
        ) as mock_llm:

            result = matcher.match_skill_pairs(
                ["SQLite"],
                ["PostgreSQL"],
            )

    mock_retrieval.assert_called_once()

    mock_llm.assert_called_once()

    assert len(result["candidate_pairs"]) == 1

    assert len(result["decisions"]) == 1

    assert result["decisions"][0]["relationship"] == (
        "partially_related"
    )


def test_empty_skills_do_not_call_llm():

    with patch.object(
        matcher,
        "generate_response",
    ) as mock_llm:

        result = matcher.match_skill_pairs(
            [],
            ["Python"],
        )

    assert result == {
        "candidate_pairs": [],
        "decisions": [],
    }

    mock_llm.assert_not_called()


def test_no_candidate_pairs_do_not_call_llm():

    with patch.object(
        matcher,
        "_retrieve_candidate_pairs",
        return_value=[],
    ):

        with patch.object(
            matcher,
            "generate_response",
        ) as mock_llm:

            result = matcher.match_skill_pairs(
                ["Python"],
                ["Accounting"],
            )

    assert result == {
        "candidate_pairs": [],
        "decisions": [],
    }

    mock_llm.assert_not_called()


def test_invalid_llm_json_raises_error():

    candidate_pairs = [
        {
            "resume_skill": "SQLite",
            "job_skill": "PostgreSQL",
            "similarity": 0.75,
        }
    ]

    with patch.object(
        matcher,
        "_retrieve_candidate_pairs",
        return_value=candidate_pairs,
    ):

        with patch.object(
            matcher,
            "generate_response",
            return_value="{ invalid json",
        ):

            with pytest.raises(ValueError):
                matcher.match_skill_pairs(
                    ["SQLite"],
                    ["PostgreSQL"],
                )


# =========================================
# 6. LLM FAILURE PROPAGATION TESTS
# =========================================

def test_llm_timeout_propagates():

    candidate_pairs = [
        {
            "resume_skill": "SQLite",
            "job_skill": "PostgreSQL",
            "similarity": 0.75,
        }
    ]

    with patch.object(
        matcher,
        "_retrieve_candidate_pairs",
        return_value=candidate_pairs,
    ):

        with patch.object(
            matcher,
            "generate_response",
            side_effect=TimeoutError(
                "Groq request timed out"
            ),
        ):

            with pytest.raises(
                TimeoutError,
                match="Groq request timed out",
            ):

                matcher.match_skill_pairs(
                    ["SQLite"],
                    ["PostgreSQL"],
                )


def test_llm_api_error_propagates():

    candidate_pairs = [
        {
            "resume_skill": "SQLite",
            "job_skill": "PostgreSQL",
            "similarity": 0.75,
        }
    ]

    with patch.object(
        matcher,
        "_retrieve_candidate_pairs",
        return_value=candidate_pairs,
    ):

        with patch.object(
            matcher,
            "generate_response",
            side_effect=RuntimeError(
                "Groq API unavailable"
            ),
        ):

            with pytest.raises(
                RuntimeError,
                match="Groq API unavailable",
            ):

                matcher.match_skill_pairs(
                    ["SQLite"],
                    ["PostgreSQL"],
                )


def test_empty_llm_response_error_propagates():

    candidate_pairs = [
        {
            "resume_skill": "SQLite",
            "job_skill": "PostgreSQL",
            "similarity": 0.75,
        }
    ]

    with patch.object(
        matcher,
        "_retrieve_candidate_pairs",
        return_value=candidate_pairs,
    ):

        with patch.object(
            matcher,
            "generate_response",
            side_effect=RuntimeError(
                "Groq returned an empty response."
            ),
        ):

            with pytest.raises(
                RuntimeError,
                match="Groq returned an empty response",
            ):

                matcher.match_skill_pairs(
                    ["SQLite"],
                    ["PostgreSQL"],
                )
