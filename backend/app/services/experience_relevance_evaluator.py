
import json
import re

from app.services.llm_service import generate_response


# =========================================
# RELEVANCE CATEGORIES AND CREDITS
# =========================================

RELEVANCE_CREDITS = {
    "equivalent": 1.00,
    "strongly_related": 0.75,
    "partially_related": 0.50,
    "unrelated": 0.00,
    "insufficient_evidence": None,
}

VALID_CLASSIFICATIONS = set(RELEVANCE_CREDITS)


# =========================================
# JSON RESPONSE PARSING
# =========================================

def _extract_json(response):
    """Extract a JSON object from the LLM response."""

    if not isinstance(response, str) or not response.strip():
        raise ValueError("Groq returned an empty response.")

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
        result = json.loads(response)

        if isinstance(result, dict):
            return result

    except json.JSONDecodeError:
        pass

    start = response.find("{")
    end = response.rfind("}")

    if start != -1 and end > start:

        try:
            result = json.loads(response[start:end + 1])

            if isinstance(result, dict):
                return result

        except json.JSONDecodeError as exc:
            raise ValueError(
                "Could not parse employment relevance JSON."
            ) from exc

    raise ValueError(
        "Groq response did not contain a valid JSON object."
    )


# =========================================
# INPUT NORMALIZATION
# =========================================

def _clean_text(value):
    if value is None:
        return ""

    if isinstance(value, str):
        return value.strip()

    return ""


def _clean_list(value):
    if not isinstance(value, list):
        return []

    return [
        item.strip()
        for item in value
        if isinstance(item, str) and item.strip()
    ]


def _prepare_employment_records(experience_records):
    """
    Validate and normalize structured employment records.

    Academic and personal projects must not be passed here.
    They belong to the separate Projects matching component.
    """

    if not isinstance(experience_records, list):
        raise ValueError(
            "experience_records must be a list."
        )

    prepared = []

    for index, record in enumerate(experience_records):

        if not isinstance(record, dict):
            raise ValueError(
                f"Employment record {index} must be a dictionary."
            )

        cleaned = {
            "record_id": index,
            "job_title": _clean_text(
                record.get("job_title")
            ),
            "company": _clean_text(
                record.get("company")
            ),
            "start_date": _clean_text(
                record.get("start_date")
            ),
            "end_date": _clean_text(
                record.get("end_date")
            ),
            "duration": _clean_text(
                record.get("duration")
            ),
            "responsibilities": _clean_list(
                record.get("responsibilities")
            ),
            "technologies": _clean_list(
                record.get("technologies")
            ),
        }

        # Ignore records containing no meaningful information.
        if not any([
            cleaned["job_title"],
            cleaned["responsibilities"],
            cleaned["technologies"],
        ]):
            continue

        prepared.append(cleaned)

    return prepared


# =========================================
# JOB INFORMATION
# =========================================

def _prepare_target_job(job):

    if isinstance(job, dict):

        title = _clean_text(job.get("title"))
        description = _clean_text(job.get("description"))
        requirements = _clean_text(job.get("requirements"))

    else:

        title = _clean_text(
            getattr(job, "title", "")
        )

        description = _clean_text(
            getattr(job, "description", "")
        )

        requirements = _clean_text(
            getattr(job, "requirements", "")
        )

    if not any([title, description, requirements]):
        raise ValueError(
            "Target job must contain a title, description, "
            "or requirements."
        )

    return {
        "title": title,
        "description": description,
        "requirements": requirements,
    }


# =========================================
# LLM EMPLOYMENT RELEVANCE EVALUATION
# =========================================

def evaluate_employment_relevance(
    experience_records,
    job,
):
    """
    Evaluate every employment record against a target job.

    The LLM evaluates:
      - Actual responsibilities
      - Work activities
      - Technologies and tools
      - Relevant domain knowledge
      - Similarity of the work performed

    It must not classify relevance based only on job titles.

    Returns one validated classification per employment record.
    """

    records = _prepare_employment_records(
        experience_records
    )

    target_job = _prepare_target_job(job)

    if not records:

        return {
            "target_job": target_job["title"],
            "evaluated_records": [],
            "total_records": 0,
        }

    prompt = """
You are an employment experience relevance evaluator
for a recruitment platform.

Your task is to evaluate each employment record against
a specific target job.

IMPORTANT PRINCIPLES:

1. Evaluate actual responsibilities, work activities,
   technologies, tools and domain knowledge.

2. Do not classify relevance based only on job titles.

3. Do not assume that two jobs are related merely because
   they belong to the IT industry.

4. Do not assume that two jobs are unrelated merely because
   their job titles are different.

5. Evaluate the actual work performed.

6. Relevant internships count as employment experience.

7. Academic and personal projects are not employment
   experience and will not be included in these records.

8. Do not invent responsibilities, technologies,
   achievements or qualifications.

9. Do not assume a technology was used unless it appears
   in the supplied employment record.

10. Consider transferable responsibilities and domain
    knowledge when deciding whether work is related.

11. Evaluate every employment record independently.

12. Do not compare employment duration when deciding
    relevance. Duration is calculated separately.

13. A job title can provide context, but actual
    responsibilities must drive the decision.

CLASSIFICATION RULES:

equivalent:
The candidate performed substantially the same type
of professional work as the target job.

Credit: 1.00

strongly_related:
The candidate performed closely related work with
substantial overlap in responsibilities, technical
knowledge or professional activities.

Credit: 0.75

partially_related:
The candidate performed some work that is meaningfully
related to the target job, but the overlap is limited.

Credit: 0.50

unrelated:
The candidate's actual responsibilities and work
activities have no meaningful relationship to the target job.

Credit: 0.00

insufficient_evidence:
The supplied employment record does not contain enough
information to make a reliable relevance decision.

Credit: null

IMPORTANT CLASSIFICATION GUIDANCE:

- A Java Backend Developer can be strongly related to
  a Python Backend Developer when the actual work involves
  backend development, APIs and business logic.

- A Frontend Developer can be partially related to a
  Python Backend Developer when the actual responsibilities
  include meaningful API integration or related work.

- An Operations Coordinator should not receive relevance
  credit merely because the candidate worked in a company
  that also has a software department.

These examples are guidance, not fixed classifications.
Evaluate the supplied evidence for each record.

EXPLANATION REQUIREMENTS:

For every record, provide:

1. classification
2. relevance_reason
3. matching_evidence
4. missing_or_different_areas

matching_evidence must contain only responsibilities,
technologies or activities explicitly supported by the
supplied employment record.

Do not invent evidence.

If there is no meaningful matching evidence, return
an empty matching_evidence list.

Return ONLY valid JSON using this structure:

{
    "evaluations": [
        {
            "record_id": 0,
            "classification": "equivalent",
            "relevance_reason": "",
            "matching_evidence": [],
            "missing_or_different_areas": []
        }
    ]
}

Every supplied record_id must appear exactly once.
Do not add records.
Do not omit records.
Do not change record_id values.
"""

    user_payload = {
        "target_job": target_job,
        "employment_records": records,
    }

    response = generate_response(
        messages=[
            {
                "role": "system",
                "content": prompt,
            },
            {
                "role": "user",
                "content": json.dumps(
                    user_payload,
                    ensure_ascii=False,
                ),
            },
        ],
        temperature=0.1,
        max_completion_tokens=3000,
    )

    extracted = _extract_json(response)

    raw_evaluations = extracted.get("evaluations")

    if not isinstance(raw_evaluations, list):
        raise ValueError(
            "Groq did not return an evaluations list."
        )

    # =====================================
    # VALIDATE LLM OUTPUT
    # =====================================

    expected_ids = {
        record["record_id"]
        for record in records
    }

    validated_by_id = {}

    for item in raw_evaluations:

        if not isinstance(item, dict):
            raise ValueError(
                "An employment evaluation is not a dictionary."
            )

        record_id = item.get("record_id")

        if (
            not isinstance(record_id, int)
            or isinstance(record_id, bool)
        ):
            raise ValueError(
                "Employment evaluation has an invalid record_id."
            )

        if record_id not in expected_ids:
            raise ValueError(
                f"Unexpected employment record_id: {record_id}"
            )

        if record_id in validated_by_id:
            raise ValueError(
                f"Duplicate employment evaluation: {record_id}"
            )

        classification = item.get("classification")

        if classification not in VALID_CLASSIFICATIONS:
            raise ValueError(
                f"Invalid relevance classification: {classification}"
            )

        reason = _clean_text(
            item.get("relevance_reason")
        )

        matching_evidence = _clean_list(
            item.get("matching_evidence")
        )

        missing_areas = _clean_list(
            item.get("missing_or_different_areas")
        )

        if not reason:
            raise ValueError(
                f"Missing relevance explanation for record {record_id}."
            )

        if (
            classification == "unrelated"
            and matching_evidence
        ):
            raise ValueError(
                f"Unrelated record {record_id} cannot contain "
                "matching evidence. Review the LLM classification."
            )

        validated_by_id[record_id] = {
            "record_id": record_id,
            "classification": classification,
            "relevance_credit": RELEVANCE_CREDITS[
                classification
            ],
            "relevance_reason": reason,
            "matching_evidence": matching_evidence,
            "missing_or_different_areas": missing_areas,
        }

    missing_ids = expected_ids - set(validated_by_id)

    if missing_ids:
        raise ValueError(
            "Groq omitted employment evaluations for record IDs: "
            f"{sorted(missing_ids)}"
        )

    # =====================================
    # COMBINE INPUT RECORDS AND EVALUATIONS
    # =====================================

    results = []

    for record in records:

        evaluation = validated_by_id[
            record["record_id"]
        ]

        results.append({
            **record,
            **evaluation,
        })

    return {
        "target_job": target_job["title"],
        "evaluated_records": results,
        "total_records": len(results),
    }
