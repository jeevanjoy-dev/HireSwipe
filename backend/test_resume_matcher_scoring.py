
import pytest
from unittest.mock import patch

from app.services import resume_matcher


# =========================================
# TEST HELPERS
# =========================================

def make_skills(*skills):
    """
    Convert skill names into the dictionary format
    expected by _semantic_skill_matching().
    """
    return {
        skill.casefold(): skill
        for skill in skills
    }


def make_decision(
    resume_skill,
    job_skill,
    relationship,
    similarity=0.80,
):
    return {
        "resume_skill": resume_skill,
        "job_skill": job_skill,
        "relationship": relationship,
        "similarity": similarity,
        "explanation": "Test relationship classification",
    }


def mock_semantic_decisions(decisions):
    return {
        "candidate_pairs": [],
        "decisions": decisions,
    }


# =========================================
# 1. EXACT MATCH
# =========================================

def test_exact_match_receives_full_credit():

    result = resume_matcher._semantic_skill_matching(
        make_skills("Python"),
        make_skills("Python"),
    )

    assert result["matched_skills"] == ["Python"]
    assert result["partially_matched_skills"] == []
    assert result["missing_skills"] == []
    assert result["skill_score"] == 1.0


# =========================================
# 2. RELATIONSHIP CREDIT
# =========================================

@pytest.mark.parametrize(
    "relationship, expected_credit, expected_category",
    [
        ("equivalent", 1.0, "matched"),
        ("strongly_related", 0.75, "matched"),
        ("partially_related", 0.5, "partial"),
        ("unrelated", 0.0, "missing"),
    ],
)
def test_relationship_credit(
    relationship,
    expected_credit,
    expected_category,
):

    decisions = [
        make_decision(
            resume_skill="Django",
            job_skill="FastAPI",
            relationship=relationship,
        )
    ]

    with patch.object(
        resume_matcher,
        "match_skill_pairs",
        return_value=mock_semantic_decisions(decisions),
    ):

        result = resume_matcher._semantic_skill_matching(
            make_skills("Django"),
            make_skills("FastAPI"),
        )

    assert result["skill_score"] == expected_credit

    if expected_category == "matched":

        assert result["matched_skills"] == ["FastAPI"]
        assert result["partially_matched_skills"] == []
        assert result["missing_skills"] == []

    elif expected_category == "partial":

        assert result["matched_skills"] == []
        assert result["partially_matched_skills"] == ["FastAPI"]
        assert result["missing_skills"] == []

    else:

        assert result["matched_skills"] == []
        assert result["partially_matched_skills"] == []
        assert result["missing_skills"] == ["FastAPI"]


# =========================================
# 3. ONE-TO-ONE MATCHING
# =========================================

def test_one_resume_skill_cannot_match_two_job_skills():

    decisions = [
        make_decision(
            resume_skill="Django",
            job_skill="FastAPI",
            relationship="strongly_related",
            similarity=0.90,
        ),
        make_decision(
            resume_skill="Django",
            job_skill="Flask",
            relationship="strongly_related",
            similarity=0.85,
        ),
    ]

    with patch.object(
        resume_matcher,
        "match_skill_pairs",
        return_value=mock_semantic_decisions(decisions),
    ):

        result = resume_matcher._semantic_skill_matching(
            make_skills("Django"),
            make_skills("FastAPI", "Flask"),
        )

    # One resume skill can satisfy only one job requirement.
    assert len(result["matched_skills"]) == 1
    assert len(result["missing_skills"]) == 1

    # 0.75 credit / 2 job requirements
    assert result["skill_score"] == 0.375

    assert len(result["match_details"]) == 1


# =========================================
# 4. FULL MATCH PRIORITY
# =========================================

def test_full_match_has_priority_over_partial_match():

    decisions = [
        make_decision(
            resume_skill="Django",
            job_skill="FastAPI",
            relationship="partially_related",
            similarity=0.99,
        ),
        make_decision(
            resume_skill="Django",
            job_skill="Flask",
            relationship="strongly_related",
            similarity=0.70,
        ),
    ]

    with patch.object(
        resume_matcher,
        "match_skill_pairs",
        return_value=mock_semantic_decisions(decisions),
    ):

        result = resume_matcher._semantic_skill_matching(
            make_skills("Django"),
            make_skills("FastAPI", "Flask"),
        )

    # Strongly related match takes priority over partial match.
    assert result["matched_skills"] == ["Flask"]

    assert result["partially_matched_skills"] == []

    assert result["missing_skills"] == ["FastAPI"]

    # 0.75 credit / 2 job requirements
    assert result["skill_score"] == 0.375
