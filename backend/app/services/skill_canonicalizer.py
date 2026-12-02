import json
import re
from collections import defaultdict

import numpy as np

from app.services.llm_service import generate_response
from app.services.embedding_service import get_sentence_model


# =========================================
# CONFIGURATION
# =========================================

SEMANTIC_THRESHOLD = 0.55
LEXICAL_THRESHOLD = 0.50
CHARACTER_THRESHOLD = 0.72

LLM_BATCH_SIZE = 40


# =========================================
# NORMALIZATION
# =========================================

def _normalize_skill(skill):
    if not isinstance(skill, str):
        return ""

    skill = skill.lower().strip()
    skill = re.sub(r"[\u2010-\u2015]", "-", skill)
    skill = re.sub(r"\s+", " ", skill)

    return skill.strip()


def _normalized_tokens(skill):
    normalized = _normalize_skill(skill)

    return set(
        re.findall(r"[a-z0-9+#.]+", normalized)
    )


def _lexical_similarity(a, b):
    tokens_a = _normalized_tokens(a)
    tokens_b = _normalized_tokens(b)

    if not tokens_a or not tokens_b:
        return 0.0

    intersection = tokens_a & tokens_b
    union = tokens_a | tokens_b

    return len(intersection) / len(union)


def _character_similarity(a, b):
    a = _normalize_skill(a)
    b = _normalize_skill(b)

    if not a or not b:
        return 0.0

    # Character-level similarity without external dependencies.
    longer = max(len(a), len(b))
    shorter = min(len(a), len(b))

    if longer == 0:
        return 1.0

    if a == b:
        return 1.0

    # Levenshtein distance.
    previous_row = list(range(len(b) + 1))

    for i, char_a in enumerate(a):

        current_row = [i + 1]

        for j, char_b in enumerate(b):

            insertions = previous_row[j + 1] + 1
            deletions = current_row[j] + 1
            substitutions = previous_row[j] + (
                char_a != char_b
            )

            current_row.append(
                min(
                    insertions,
                    deletions,
                    substitutions,
                )
            )

        previous_row = current_row

    distance = previous_row[-1]

    return 1.0 - (distance / longer)


# =========================================
# JSON RESPONSE PARSING
# =========================================

def _parse_json_response(response):
    if not isinstance(response, str):
        raise ValueError(
            "LLM response must be a string."
        )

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

        start = response.find("{")
        end = response.rfind("}")

        if start >= 0 and end > start:

            try:
                return json.loads(
                    response[start:end + 1]
                )

            except json.JSONDecodeError:
                pass

    raise ValueError(
        "Unable to parse canonicalizer JSON response."
    )


# =========================================
# INPUT PREPARATION
# =========================================

def _prepare_skill_entries(skill_evidence):
    """
    Accept flat skill evidence.

    Expected format:
    [
        {
            "skill": "FastAPI",
            "evidence": "Built APIs using FastAPI",
            "context": "project",
            "source_verified": True
        }
    ]
    """

    entries = []

    if not isinstance(skill_evidence, list):
        return entries

    for item in skill_evidence:

        if not isinstance(item, dict):
            continue

        skill = item.get("skill")

        if not isinstance(skill, str):
            continue

        skill = skill.strip()

        if not skill:
            continue

        evidence = item.get("evidence", "")

        if not isinstance(evidence, str):
            evidence = ""

        context = item.get("context", "other")

        if not isinstance(context, str):
            context = "other"

        entries.append(
            {
                "skill": skill,
                "evidence": evidence.strip(),
                "context": context.strip().lower(),
                "source_verified": bool(
                    item.get("source_verified", False)
                ),
            }
        )

    return entries


# =========================================
# EXACT DUPLICATE GROUPING
# =========================================

def _group_exact_names(entries):
    """
    Group skills that have identical normalized names.

    This step does not perform semantic merging.
    """

    groups = defaultdict(list)

    for entry in entries:

        key = _normalize_skill(entry["skill"])

        if not key:
            continue

        groups[key].append(entry)

    return groups


# =========================================
# CANDIDATE GENERATION
# =========================================

def _generate_candidate_pairs(skill_names):
    """
    Generate candidate skill pairs using:

    - Sentence Transformer cosine similarity
    - Lexical similarity
    - Character similarity

    These metrics only identify candidates.
    They do not determine whether skills are equivalent.
    """

    unique_names = list(
        dict.fromkeys(skill_names)
    )

    if len(unique_names) < 2:
        return []

    model = get_sentence_model()

    embeddings = model.encode(
        unique_names,
        convert_to_numpy=True,
        normalize_embeddings=True,
    )

    similarity_matrix = np.dot(
        embeddings,
        embeddings.T,
    )

    candidates = []

    for i in range(len(unique_names)):

        for j in range(i + 1, len(unique_names)):

            name_a = unique_names[i]
            name_b = unique_names[j]

            semantic_similarity = float(
                similarity_matrix[i, j]
            )

            lexical_similarity = _lexical_similarity(
                name_a,
                name_b,
            )

            character_similarity = _character_similarity(
                name_a,
                name_b,
            )

            candidate = (
                semantic_similarity >= SEMANTIC_THRESHOLD
                or lexical_similarity >= LEXICAL_THRESHOLD
                or character_similarity >= CHARACTER_THRESHOLD
            )

            if candidate:

                candidates.append(
                    {
                        "id": len(candidates),
                        "skill_a": name_a,
                        "skill_b": name_b,
                        "semantic_similarity": semantic_similarity,
                        "lexical_similarity": lexical_similarity,
                        "character_similarity": character_similarity,
                    }
                )

    return candidates


# =========================================
# LLM EQUIVALENCE DECISION
# =========================================

def _classify_candidate_batch(candidates):
    """
    Ask the LLM whether each candidate pair represents
    the same skill or merely related skills.
    """

    if not candidates:
        return []

    prompt = """
You are a technical skill equivalence classifier.

Determine whether each pair of skill names refers to
the SAME technical skill.

This is an open-vocabulary task.

Do not use a fixed skill taxonomy.

IMPORTANT:

Equivalent means the names represent the same skill,
including legitimate naming variations, abbreviations,
or synonymous names.

Related technologies are NOT equivalent.

Examples of distinctions:

- A programming language and its framework are different.
- A framework and a library are different unless the names
  genuinely refer to the same technology.
- A database and a database query language are different.
- A technology and a tool that works with it are different.
- Technologies that are commonly used together are not
  automatically equivalent.

Do not merge merely because one skill is a subset,
extension, dependency, replacement, ecosystem member,
or commonly used alongside another.

For each pair, return:

- id: original candidate ID
- equivalent: true or false
- canonical_name: the best skill name if equivalent,
  otherwise an empty string

Canonical naming rules:

1. Prefer a standard, recognizable technical name.
2. Prefer an existing name from the pair when possible.
3. Do not invent a third technology.
4. Do not change a skill into a broader category.
5. Do not merge related but distinct skills.

Return only valid JSON.

FORMAT:

{
    "results": [
        {
            "id": 0,
            "equivalent": true,
            "canonical_name": "Example"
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
                "content": json.dumps(
                    candidates,
                    ensure_ascii=False,
                ),
            },
        ],
        temperature=0.0,
        max_completion_tokens=3000,
    )

    parsed = _parse_json_response(response)

    results = parsed.get("results", [])

    if not isinstance(results, list):
        raise ValueError(
            "LLM equivalence response must contain a results list."
        )

    validated_results = []

    valid_ids = {
        candidate["id"]
        for candidate in candidates
    }

    for item in results:

        if not isinstance(item, dict):
            continue

        candidate_id = item.get("id")

        if candidate_id not in valid_ids:
            continue

        equivalent = item.get("equivalent")

        if not isinstance(equivalent, bool):
            continue

        canonical_name = item.get(
            "canonical_name",
            "",
        )

        if not isinstance(canonical_name, str):
            canonical_name = ""

        validated_results.append(
            {
                "id": candidate_id,
                "equivalent": equivalent,
                "canonical_name": canonical_name.strip(),
            }
        )

    return validated_results


def _classify_candidates(candidates):
    """
    Process candidate pairs in batches.
    """

    results = []

    for start in range(
        0,
        len(candidates),
        LLM_BATCH_SIZE,
    ):

        batch = candidates[
            start:start + LLM_BATCH_SIZE
        ]

        try:

            batch_results = _classify_candidate_batch(
                batch
            )

            results.extend(batch_results)

        except Exception as exc:

            print(
                "Skill equivalence batch failed:",
                exc,
            )

            # Fail safely: no semantic merging for this batch.

    return results


# =========================================
# UNION-FIND
# =========================================

class UnionFind:

    def __init__(self, items):
        self.parent = {
            item: item
            for item in items
        }

    def find(self, item):

        if self.parent[item] != item:

            self.parent[item] = self.find(
                self.parent[item]
            )

        return self.parent[item]

    def union(self, a, b):

        root_a = self.find(a)
        root_b = self.find(b)

        if root_a != root_b:

            self.parent[root_b] = root_a


# =========================================
# BUILD SEMANTIC GROUPS
# =========================================

def _build_semantic_groups(
    skill_names,
    candidates,
    equivalence_results,
):
    """
    Merge skills only when the LLM explicitly confirms
    equivalence.
    """

    union_find = UnionFind(skill_names)

    candidate_lookup = {
        candidate["id"]: candidate
        for candidate in candidates
    }

    canonical_names = {}

    for result in equivalence_results:

        if not result.get("equivalent"):
            continue

        candidate = candidate_lookup.get(
            result["id"]
        )

        if not candidate:
            continue

        skill_a = candidate["skill_a"]
        skill_b = candidate["skill_b"]

        union_find.union(
            skill_a,
            skill_b,
        )

        canonical_name = result.get(
            "canonical_name",
            "",
        )

        if canonical_name:

            canonical_names[
                skill_a
            ] = canonical_name

            canonical_names[
                skill_b
            ] = canonical_name

    groups = defaultdict(list)

    for skill in skill_names:

        root = union_find.find(skill)

        groups[root].append(skill)

    return groups, canonical_names


# =========================================
# SELECT CANONICAL NAME
# =========================================

def _select_canonical_name(
    group,
    canonical_names,
):
    """
    Choose a canonical name for a merged skill group.

    Uses LLM-provided canonical names where available.
    Otherwise uses the most frequently represented name.
    """

    proposed_names = []

    for skill in group:

        proposed = canonical_names.get(skill)

        if proposed:
            proposed_names.append(proposed)

    if proposed_names:

        counts = defaultdict(int)

        for name in proposed_names:
            counts[name] += 1

        return max(
            counts,
            key=counts.get,
        )

    return group[0]


# =========================================
# MERGE EVIDENCE
# =========================================

def _merge_group_evidence(
    group,
    exact_groups,
    canonical_names,
):
    """
    Combine evidence from all skills in a semantic group.
    """

    merged_evidence = []

    source_names = []

    verified_values = []

    for skill in group:

        source_names.append(skill)

        exact_entries = exact_groups.get(
            _normalize_skill(skill),
            [],
        )

        for entry in exact_entries:

            evidence_item = {
                "text": entry["evidence"],
                "context": entry["context"],
            }

            if evidence_item not in merged_evidence:
                merged_evidence.append(
                    evidence_item
                )

            verified_values.append(
                entry["source_verified"]
            )

    canonical_name = _select_canonical_name(
        group,
        canonical_names,
    )

    return {
        "skill": canonical_name,
        "source_names": source_names,
        "evidence": merged_evidence,
        "source_verified": (
            bool(verified_values)
            and all(verified_values)
        ),
    }


# =========================================
# MAIN CANONICALIZATION PIPELINE
# =========================================

def canonicalize_skills(skill_evidence):
    """
    Open-vocabulary skill canonicalization.

    Input:
        Flat evidence entries.

    Output:
        Grouped skills with consolidated evidence.

    No fixed technical skill taxonomy is used.

    Steps:

        1. Clean input.
        2. Group exact duplicate skill names.
        3. Generate embedding-based candidate pairs.
        4. Ask LLM whether candidates are equivalent.
        5. Merge only confirmed equivalent skills.
        6. Consolidate evidence.
    """

    entries = _prepare_skill_entries(
        skill_evidence
    )

    if not entries:
        return []

    # Step 1: exact-name grouping.
    exact_groups = _group_exact_names(
        entries
    )

    skill_names = [
        group[0]["skill"]
        for group in exact_groups.values()
    ]

    if not skill_names:
        return []

    # Step 2: candidate generation.
    candidates = _generate_candidate_pairs(
        skill_names
    )

    # Step 3: LLM equivalence decisions.
    equivalence_results = _classify_candidates(
        candidates
    )

    # Step 4: semantic group construction.
    semantic_groups, canonical_names = (
        _build_semantic_groups(
            skill_names,
            candidates,
            equivalence_results,
        )
    )

    # Step 5: merge evidence.
    canonicalized = []

    for group in semantic_groups.values():

        canonicalized.append(
            _merge_group_evidence(
                group,
                exact_groups,
                canonical_names,
            )
        )

    return canonicalized