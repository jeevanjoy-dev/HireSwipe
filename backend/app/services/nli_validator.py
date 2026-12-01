
from functools import lru_cache
import re

import torch
from transformers import (
    AutoTokenizer,
    AutoModelForSequenceClassification,
)

from app.services.skill_extractor import SKILL_TAXONOMY


MODEL_NAME = "cross-encoder/nli-deberta-v3-large"

ENTAILMENT_THRESHOLD = 0.70
CONTRADICTION_THRESHOLD = 0.70
CONFIDENCE_MARGIN = 0.10

MAX_LENGTH = 512


# --------------------------------------------------
# BUILD SKILL ALIAS LOOKUP
# --------------------------------------------------

def _build_skill_alias_lookup():
    """
    Build a canonical skill -> aliases mapping
    from the existing skill taxonomy.
    """

    lookup = {}

    for category_skills in SKILL_TAXONOMY.values():
        for canonical_name, aliases in category_skills.items():
            lookup[canonical_name.casefold()] = {
                str(alias).casefold()
                for alias in [canonical_name, *aliases]
            }

    return lookup


SKILL_ALIAS_LOOKUP = _build_skill_alias_lookup()


def get_skill_aliases(skill: str) -> list[str]:
    """
    Return recognized names and aliases for a skill.
    """

    normalized_skill = str(skill).strip().casefold()

    aliases = SKILL_ALIAS_LOOKUP.get(normalized_skill)

    if aliases:
        return sorted(aliases, key=len, reverse=True)

    return [normalized_skill]


# --------------------------------------------------
# BUILD SKILL HYPOTHESIS
# --------------------------------------------------

def build_skill_hypothesis(skill: str, context: str) -> str:

    skill = str(skill).strip()
    context = str(context).strip().lower()

    if context == "experience":
        return f"The candidate has practical experience using {skill}."

    if context == "project":
        return f"The candidate has used {skill} in a project."

    if context == "education":
        return f"The candidate has learned about {skill} through education."

    if context == "certification":
        return f"The candidate has a certification related to {skill}."

    if context == "skills":
        return f"The candidate has used {skill}."

    if context == "summary":
        return f"The candidate has knowledge or experience with {skill}."

    return (
        f"The candidate has demonstrated knowledge or experience with {skill}."
    )


# --------------------------------------------------
# CHECK WHETHER TARGET SKILL APPEARS IN EVIDENCE
# --------------------------------------------------

def mentions_skill(evidence: str, skill: str) -> bool:
    """
    Check whether the skill or a recognized alias
    appears in the evidence.

    This checks for a mention, not proficiency.
    """

    evidence = str(evidence).casefold()

    aliases = get_skill_aliases(skill)

    for alias in aliases:
        pattern = rf"(?<!\w){re.escape(alias)}(?!\w)"

        if re.search(pattern, evidence):
            return True

    return False


# --------------------------------------------------
# CHECK FOR EXPLICIT NEGATIVE EVIDENCE
# --------------------------------------------------

def has_explicit_negative_evidence(
    evidence: str,
    skill: str,
) -> bool:
    """
    Detect explicit statements denying experience
    or knowledge of the target skill.
    """

    evidence = str(evidence).casefold()
    aliases = get_skill_aliases(skill)

    negative_patterns = [
        r"\bno\s+(?:professional\s+)?experience\s+"
        r"(?:with|using|in|of)\s+{skill}\b",

        r"\b(?:have|has|had)\s+not\s+"
        r"(?:used|worked with)\s+{skill}\b",

        r"\bnever\s+(?:used|worked with)\s+{skill}\b",

        r"\bunfamiliar with\s+{skill}\b",

        r"\black(?:s|ing)?\s+experience\s+"
        r"(?:with|using)\s+{skill}\b",

        r"\bno\s+knowledge\s+of\s+{skill}\b",
    ]

    for alias in aliases:
        escaped_alias = re.escape(alias)

        for pattern in negative_patterns:
            compiled_pattern = pattern.format(
                skill=escaped_alias
            )

            if re.search(compiled_pattern, evidence):
                return True

    return False


# --------------------------------------------------
# LOAD NLI MODEL
# --------------------------------------------------

@lru_cache(maxsize=1)
def get_nli_model():

    tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)

    model = AutoModelForSequenceClassification.from_pretrained(
        MODEL_NAME
    )

    device = torch.device(
        "cuda" if torch.cuda.is_available() else "cpu"
    )

    model.to(device)
    model.eval()

    return tokenizer, model, device


# --------------------------------------------------
# IDENTIFY NLI LABELS
# --------------------------------------------------

def _get_label_mapping(model):

    id2label = model.config.id2label

    mapping = {}

    for label_id, label_name in id2label.items():

        label = str(label_name).lower()

        if "entail" in label:
            mapping["entailment"] = int(label_id)

        elif "contrad" in label:
            mapping["contradiction"] = int(label_id)

        elif "neutral" in label:
            mapping["neutral"] = int(label_id)

    required = {
        "entailment",
        "contradiction",
        "neutral",
    }

    if not required.issubset(mapping):
        raise ValueError(
            f"Unable to identify NLI labels: {id2label}"
        )

    return mapping


# --------------------------------------------------
# CLASSIFY MODEL PROBABILITIES
# --------------------------------------------------

def _classify_scores(scores, label_mapping):

    entailment_score = float(
        scores[label_mapping["entailment"]]
    )

    contradiction_score = float(
        scores[label_mapping["contradiction"]]
    )

    neutral_score = float(
        scores[label_mapping["neutral"]]
    )

    score_map = {
        "entailment": entailment_score,
        "contradiction": contradiction_score,
        "neutral": neutral_score,
    }

    ordered_scores = sorted(
        score_map.values(),
        reverse=True,
    )

    margin = ordered_scores[0] - ordered_scores[1]

    predicted_label = max(
        score_map,
        key=score_map.get,
    )

    if (
        predicted_label == "entailment"
        and entailment_score >= ENTAILMENT_THRESHOLD
        and margin >= CONFIDENCE_MARGIN
    ):
        validation_status = "supported"

    elif (
        predicted_label == "contradiction"
        and contradiction_score >= CONTRADICTION_THRESHOLD
        and margin >= CONFIDENCE_MARGIN
    ):
        validation_status = "contradicted"

    else:
        validation_status = "insufficient_evidence"

    return {
        "entailment_score": round(entailment_score, 4),
        "contradiction_score": round(contradiction_score, 4),
        "neutral_score": round(neutral_score, 4),
        "predicted_label": predicted_label,
        "confidence_margin": round(margin, 4),
        "validation_status": validation_status,
    }


# --------------------------------------------------
# APPLY FINAL SKILL EVIDENCE DECISION
# --------------------------------------------------

def _apply_skill_evidence_decision(
    classification: dict,
    evidence: str,
    skill: str,
) -> dict:
    """
    Apply the requested evidence-based decision rules.

    1. Skill absent from evidence -> neutral.
    2. Explicit negative evidence -> contradiction.
    3. Positive skill mention -> entailment.

    The original NLI prediction and probabilities are preserved.
    """

    nli_predicted_label = classification["predicted_label"]

    skill_is_mentioned = mentions_skill(evidence, skill)

    negative_evidence = has_explicit_negative_evidence(
        evidence,
        skill,
    )

    classification["nli_predicted_label"] = nli_predicted_label

    classification["skill_mentioned_in_evidence"] = (
        skill_is_mentioned
    )

    classification["explicit_negative_evidence"] = (
        negative_evidence
    )

    # Rule 1: Skill is not mentioned.
    if not skill_is_mentioned:

        classification["predicted_label"] = "neutral"

        classification["validation_status"] = (
            "insufficient_evidence"
        )

        classification["decision_reason"] = (
            "The target skill was not found in the evidence. "
            "Unrelated evidence does not establish the skill "
            "or its absence."
        )

    # Rule 2: Explicit negative evidence.
    elif negative_evidence:

        classification["predicted_label"] = "contradiction"

        classification["validation_status"] = "contradicted"

        classification["decision_reason"] = (
            "The evidence explicitly denies experience "
            "or knowledge of the target skill."
        )

    # Rule 3: Skill is positively mentioned.
    else:

        classification["predicted_label"] = "entailment"

        classification["validation_status"] = "supported"

        classification["decision_reason"] = (
            "The target skill is positively mentioned "
            "in the verified evidence."
        )

    return classification


# --------------------------------------------------
# VALIDATE SKILL EVIDENCE
# --------------------------------------------------

def validate_skill_evidence(
    skill_evidence: list[dict],
    batch_size: int = 8,
) -> list[dict]:

    if not isinstance(skill_evidence, list):
        raise ValueError("skill_evidence must be a list.")

    if not isinstance(batch_size, int) or batch_size < 1:
        raise ValueError("batch_size must be at least 1.")

    if not skill_evidence:
        return []

    tokenizer, model, device = get_nli_model()

    label_mapping = _get_label_mapping(model)

    results = [None] * len(skill_evidence)

    valid_items = []

    # --------------------------------------------------
    # PREPARE EVIDENCE
    # --------------------------------------------------

    for index, item in enumerate(skill_evidence):

        if not isinstance(item, dict):
            continue

        skill = item.get("skill")
        evidence = item.get("evidence")
        context = item.get("context", "other")

        if not isinstance(skill, str):
            continue

        if not isinstance(evidence, str):
            continue

        skill = skill.strip()
        evidence = evidence.strip()

        if not skill or not evidence:
            continue

        if item.get("source_verified") is not True:

            results[index] = {
                **item,
                "validation_status": "rejected_unverified",
                "reason": (
                    "Evidence has not been verified "
                    "against the original resume."
                ),
            }

            continue

        hypothesis = build_skill_hypothesis(
            skill,
            context,
        )

        valid_items.append({
            "index": index,
            "item": {
                **item,
                "skill": skill,
                "evidence": evidence,
                "context": context,
            },
            "hypothesis": hypothesis,
        })

    # --------------------------------------------------
    # BATCH INFERENCE
    # --------------------------------------------------

    for start in range(0, len(valid_items), batch_size):

        batch = valid_items[start:start + batch_size]

        premises = [
            entry["item"]["evidence"]
            for entry in batch
        ]

        hypotheses = [
            entry["hypothesis"]
            for entry in batch
        ]

        encoded = tokenizer(
            premises,
            hypotheses,
            padding=True,
            truncation=True,
            max_length=MAX_LENGTH,
            return_tensors="pt",
        )

        encoded = {
            key: value.to(device)
            for key, value in encoded.items()
        }

        with torch.inference_mode():

            outputs = model(**encoded)

            probabilities = torch.softmax(
                outputs.logits,
                dim=-1,
            )

        probabilities = probabilities.cpu().tolist()

        # --------------------------------------------------
        # PROCESS RESULTS
        # --------------------------------------------------

        for entry, scores in zip(batch, probabilities):

            classification = _classify_scores(
                scores,
                label_mapping,
            )

            item = entry["item"]

            classification = _apply_skill_evidence_decision(
                classification=classification,
                evidence=item["evidence"],
                skill=item["skill"],
            )

            index = entry["index"]

            results[index] = {
                **item,
                "hypothesis": entry["hypothesis"],
                **classification,
            }

    return [
        result
        for result in results
        if result is not None
    ]
