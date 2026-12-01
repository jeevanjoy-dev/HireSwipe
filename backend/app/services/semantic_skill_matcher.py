
import json
import re

import numpy as np

from app.services.embedding_service import get_sentence_model
from app.services.llm_service import generate_response


# =========================================
# CONFIGURATION
# =========================================

SEMANTIC_CANDIDATE_THRESHOLD = 0.35

RELATIONSHIP_TYPES = {
    "equivalent",
    "strongly_related",
    "partially_related",
    "unrelated",
}


# =========================================
# TEXT NORMALIZATION
# =========================================

def _normalize_skill(skill):
    """Normalize formatting without changing meaning."""

    if not isinstance(skill, str):
        return ""

    skill = skill.casefold().strip()
    skill = re.sub(r"[_-]+", " ", skill)
    skill = re.sub(r"\s+", " ", skill)

    return skill


def _clean_skill_list(skills):
    """Remove empty and duplicate skill names."""

    if isinstance(skills, str):
        skills = [skills]

    if not isinstance(skills, list):
        return []

    cleaned = []
    seen = set()

    for skill in skills:

        if isinstance(skill, dict):
            skill = skill.get("skill")

        if not isinstance(skill, str):
            continue

        skill = skill.strip()

        if not skill:
            continue

        normalized = _normalize_skill(skill)

        if normalized in seen:
            continue

        seen.add(normalized)
        cleaned.append(skill)

    return cleaned


# =========================================
# SEMANTIC CANDIDATE RETRIEVAL
# =========================================

def _retrieve_candidate_pairs(
    resume_skills,
    job_skills,
):
    """
    Retrieve potentially related skill pairs using
    Sentence Transformer embeddings.

    Cosine similarity is used only for candidate
    retrieval. It does not determine the final
    relationship classification.
    """

    if not resume_skills or not job_skills:
        return []

    model = get_sentence_model()

    all_skills = resume_skills + job_skills

    embeddings = model.encode(
        all_skills,
        normalize_embeddings=True,
        convert_to_numpy=True,
    )

    resume_embeddings = embeddings[
        :len(resume_skills)
    ]

    job_embeddings = embeddings[
        len(resume_skills):
    ]

    similarity_matrix = np.dot(
        resume_embeddings,
        job_embeddings.T,
    )

    candidate_pairs = []

    for resume_index, resume_skill in enumerate(
        resume_skills
    ):

        for job_index, job_skill in enumerate(
            job_skills
        ):

            similarity = float(
                similarity_matrix[
                    resume_index,
                    job_index,
                ]
            )

            if similarity >= SEMANTIC_CANDIDATE_THRESHOLD:

                candidate_pairs.append({
                    "resume_skill": resume_skill,
                    "job_skill": job_skill,
                    "similarity": round(
                        similarity,
                        4,
                    ),
                })

    return candidate_pairs


# =========================================
# LLM SEMANTIC JUDGMENT
# =========================================

SEMANTIC_JUDGE_PROMPT = """
You are an expert technical skill relationship
classifier used in an AI resume-job matching system.

Compare each resume skill with its corresponding
job requirement.

Classify each pair into exactly ONE category.

RELATIONSHIP CATEGORIES:

1. equivalent

Both expressions represent the same technical
skill or capability, despite differences in terminology.

Examples:
- REST API and RESTful API
- JavaScript and JS

2. strongly_related

The skills are different, but the resume skill
demonstrates substantial technical capability
directly relevant to the job requirement.

They are not interchangeable or identical.

Examples:
- FastAPI and Flask
- React and frontend development

3. partially_related

The skills share some relevant concepts or technical
knowledge, but the resume skill demonstrates only
limited overlap with the job requirement.

Examples:
- SQL and PostgreSQL
- HTML and React

4. unrelated

The skills represent different technical capabilities
with no meaningful direct relationship.

Examples:
- Docker and graphic design
- Python and accounting

IMPORTANT CLASSIFICATION RULES:

- Do not classify skills as equivalent merely because
  they belong to the same technology stack.
- A programming language is not equivalent to its framework.
- A framework is not equivalent to a programming language.
- A database is not equivalent to SQL.
- A tool is not automatically equivalent to the concept
  that the tool implements.
- Judge technical meaning, not just word similarity.
- Do not invent resume evidence.
- Similarity scores are retrieval information only.
  They must not determine the classification.
- When uncertain, choose partially_related or unrelated.
- Do not inflate relationships.
- Classify each pair independently.

Return valid JSON only.

Required structure:

{
    "decisions": [
        {
            "pair_id": 0,
            "relationship": "equivalent",
            "explanation": "Brief explanation"
        }
    ]
}

Return exactly one decision for every supplied pair.
"""


# =========================================
# RESPONSE PARSING
# =========================================

def _parse_json_response(response):
    """Parse JSON returned by the LLM."""

    if not isinstance(response, str):
        raise ValueError(
            "LLM response must be a string."
        )

    response = response.strip()

    if not response:
        raise ValueError(
            "LLM returned an empty response."
        )

    response = re.sub(
        r"^```(?:json)?\s*|\s*```$",
        "",
        response,
        flags=re.IGNORECASE,
    ).strip()

    try:
        parsed = json.loads(response)

    except json.JSONDecodeError as error:
        raise ValueError(
            "LLM returned invalid JSON."
        ) from error

    if not isinstance(parsed, dict):
        raise ValueError(
            "LLM response must be a JSON object."
        )

    return parsed


# =========================================
# VALIDATE LLM DECISIONS
# =========================================

def _validate_decisions(
    parsed_response,
    candidate_pairs,
):
    """
    Validate LLM decisions against the original
    candidate pairs.

    Invalid, duplicate, or unknown pair IDs
    are ignored.
    """

    decisions = parsed_response.get("decisions")

    if not isinstance(decisions, list):
        raise ValueError(
            "LLM response is missing decisions."
        )

    validated = []
    seen_pair_ids = set()

    for decision in decisions:

        if not isinstance(decision, dict):
            continue

        pair_id = decision.get("pair_id")

        relationship = decision.get("relationship")

        explanation = decision.get(
            "explanation",
            "",
        )

        # bool is a subclass of int in Python,
        # so use an exact type check.
        if type(pair_id) is not int:
            continue

        if (
            pair_id < 0
            or pair_id >= len(candidate_pairs)
        ):
            continue

        if pair_id in seen_pair_ids:
            continue

        if relationship not in RELATIONSHIP_TYPES:
            continue

        if not isinstance(explanation, str):
            explanation = ""

        seen_pair_ids.add(pair_id)

        pair = candidate_pairs[pair_id]

        validated.append({

            "pair_id": pair_id,

            "resume_skill": pair["resume_skill"],

            "job_skill": pair["job_skill"],

            "similarity": pair["similarity"],

            "relationship": relationship,

            "explanation": explanation.strip(),

        })

    return validated


# =========================================
# SEMANTIC MATCHING
# =========================================

def match_skill_pairs(
    resume_skills,
    job_skills,
):
    """
    Compare resume skills with job requirements.

    Pipeline:

        1. Clean skill names.
        2. Generate Sentence Transformer embeddings.
        3. Retrieve candidate pairs.
        4. Ask the LLM to classify relationships.
        5. Validate the LLM decisions.
        6. Return structured results.

    Scoring is handled separately by resume_matcher.py.
    """

    resume_skills = _clean_skill_list(
        resume_skills
    )

    job_skills = _clean_skill_list(
        job_skills
    )

    if not resume_skills or not job_skills:
        return {
            "candidate_pairs": [],
            "decisions": [],
        }

    candidate_pairs = _retrieve_candidate_pairs(
        resume_skills,
        job_skills,
    )

    if not candidate_pairs:
        return {
            "candidate_pairs": [],
            "decisions": [],
        }

    # Assign unique IDs to candidate pairs.

    numbered_pairs = []

    for pair_id, pair in enumerate(candidate_pairs):

        numbered_pairs.append({
            "pair_id": pair_id,
            **pair,
        })

    # -------------------------------------
    # LLM REQUEST
    # -------------------------------------

    messages = [

        {
            "role": "system",
            "content": SEMANTIC_JUDGE_PROMPT,
        },

        {
            "role": "user",
            "content": json.dumps(
                numbered_pairs,
                ensure_ascii=False,
                indent=2,
            ),
        },

    ]

    response = generate_response(
        messages=messages,
        temperature=0.1,
        max_completion_tokens=4000,
    )

    # -------------------------------------
    # PARSE AND VALIDATE
    # -------------------------------------

    parsed_response = _parse_json_response(
        response
    )

    decisions = _validate_decisions(
        parsed_response,
        candidate_pairs,
    )

    return {

        "candidate_pairs": candidate_pairs,

        "decisions": decisions,

    }
