import time
from pathlib import Path
from types import SimpleNamespace

from app.services.resume_parser import (
    extract_resume_text,
    extract_resume_sections,
)

from app.services.llm_resume_extractor import (
    extract_resume_information,
)

from app.services.resume_matcher import (
    calculate_job_match,
)


# =====================================
# UTILITY FUNCTIONS
# =====================================

def safe_list(value):
    return value if isinstance(value, list) else []


def safe_dict(value):
    return value if isinstance(value, dict) else {}


# =====================================
# 1. RESUME FILE PATH
# =====================================

resume_path = Path(
    r"C:\Users\User\Downloads\Alex_Thomas_Resume.pdf"
)

if not resume_path.exists():
    raise FileNotFoundError(
        f"Resume not found: {resume_path}"
    )


# =====================================
# 2. EXTRACT RESUME TEXT
# =====================================

print("\n========== RESUME TEXT EXTRACTION ==========")

start = time.perf_counter()

resume_text = extract_resume_text(
    resume_path
)

text_extraction_time = (
    time.perf_counter() - start
)

print(
    "Text extraction completed:",
    round(text_extraction_time, 2),
    "seconds",
)


# =====================================
# 3. TRADITIONAL RESUME SECTION PARSING
# =====================================

print("\n========== RESUME SECTION PARSING ==========")

start = time.perf_counter()

resume_sections = extract_resume_sections(
    resume_path
)

parsing_time = (
    time.perf_counter() - start
)

print(
    "Section parsing completed:",
    round(parsing_time, 2),
    "seconds",
)


# =====================================
# 4. LLM RESUME EXTRACTION
# =====================================

print("\n========== LLM RESUME EXTRACTION ==========")

start = time.perf_counter()

llm_result = extract_resume_information(
    resume_text
)

llm_extraction_time = (
    time.perf_counter() - start
)


# =====================================
# 5. DISPLAY CLASSIFIED SECTIONS
# =====================================

print("\n========== CLASSIFIED RESUME SECTIONS ==========")

llm_sections = safe_dict(
    llm_result.get(
        "sections",
        {},
    )
)

for section, content in llm_sections.items():

    if isinstance(content, str) and content.strip():

        print(f"\n[{section.upper()}]")
        print(content)


# =====================================
# 6. DISPLAY GROUPED SKILL EVIDENCE
# =====================================

print("\n========== EXTRACTED SKILL EVIDENCE ==========")

skill_evidence = safe_list(
    llm_result.get("skill_evidence", [])
)

for item in skill_evidence:

    if not isinstance(item, dict):
        continue

    print(f"\nSkill: {item.get('skill')}")

    evidence_items = safe_list(
        item.get("evidence", [])
    )

    for evidence_item in evidence_items:

        if isinstance(evidence_item, dict):

            print(
                "Evidence:",
                evidence_item.get("text", "")
            )

            print(
                "Context:",
                evidence_item.get("context", "")
            )

        elif isinstance(evidence_item, str):

            print("Evidence:", evidence_item)


# =====================================
# 7. DISPLAY VALIDATION RESULTS
# =====================================

validation_result = safe_dict(
    llm_result.get("validation_results", {})
)

print("\n========== LLM EVIDENCE VALIDATION ==========")

supported_skills = safe_list(
    validation_result.get("supported_skills", [])
)

unsupported_skills = safe_list(
    validation_result.get("unsupported_skills", [])
)

rejected_evidence = safe_list(
    validation_result.get("rejected_evidence", [])
)


# -------------------------------------
# SUPPORTED SKILLS
# -------------------------------------

print("\nSUPPORTED SKILLS")

for item in supported_skills:

    if not isinstance(item, dict):
        continue

    print(f"\nSkill: {item.get('skill')}")

    print("Evidence:")

    for evidence_item in safe_list(
        item.get("evidence", [])
    ):

        if isinstance(evidence_item, dict):

            print(
                " -",
                evidence_item.get("text", "")
            )

            print(
                "   Context:",
                evidence_item.get("context", "")
            )

        elif isinstance(evidence_item, str):

            print(" -", evidence_item)


# -------------------------------------
# UNSUPPORTED SKILLS
# -------------------------------------

print("\nUNSUPPORTED SKILLS")

for item in unsupported_skills:

    if isinstance(item, dict):

        print("\nSkill:", item.get("skill"))

        print(
            "Reason:",
            item.get("reason", "")
        )

    else:

        print("-", item)


# -------------------------------------
# REJECTED EVIDENCE
# -------------------------------------

print("\nREJECTED EVIDENCE")

for item in rejected_evidence:

    if isinstance(item, dict):

        print("\nSkill:", item.get("skill"))

        print(
            "Evidence:",
            item.get("evidence", "")
        )

        print(
            "Context:",
            item.get("context", "")
        )

        print(
            "Reason:",
            item.get("reason", "")
        )

    else:

        print("-", item)

# =====================================
# 8. SAMPLE JOB FOR TESTING
# =====================================

job = SimpleNamespace(
    id=101,

    title="Python Backend Developer",

    description="""
        Develop backend applications using Python and FastAPI.
        Build REST APIs and manage PostgreSQL databases using SQLAlchemy.
        Implement authentication and scalable backend services.
        Collaborate with frontend developers.

        I have no professional experience with Docker, Kubernetes, or GraphQL,
        and I have never developed applications using these technologies.
    """,

    requirements="""
        Python, FastAPI, PostgreSQL, SQLAlchemy,
        REST APIs, Docker, JWT Authentication
    """,

    experience_min=1,
    experience_max=3,
)


# =====================================
# 9. TEMPORARY PREPROCESSED JOB SKILLS
# =====================================

print(
    "\n========== TEMPORARY JOB SKILL INPUT =========="
)

# This is manually prepared test data.
# The job-side skill extraction pipeline
# will be implemented separately.

job_skills = [
    "Python",
    "FastAPI",
    "PostgreSQL",
    "SQLAlchemy",
    "REST APIs",
    "Docker",
    "JWT Authentication",
]

print(
    "Job skills:",
    job_skills,
)


# =====================================
# 10. DISPLAY STRUCTURED EMPLOYMENT RECORDS
# =====================================

print("\n========== STRUCTURED EMPLOYMENT RECORDS ==========")

experience_records = safe_list(
    llm_result.get(
        "experience_records",
        [],
    )
)

print(
    "Total employment records:",
    len(experience_records),
)

for record in experience_records:

    if not isinstance(record, dict):
        continue

    print(
        "\nJob title:",
        record.get("job_title"),
    )

    print(
        "Company:",
        record.get("company"),
    )

    print(
        "Start date:",
        record.get("start_date"),
    )

    print(
        "End date:",
        record.get("end_date"),
    )

    print(
        "Duration:",
        record.get("duration"),
    )

    print(
        "Responsibilities:",
        record.get("responsibilities", []),
    )

    print(
        "Technologies:",
        record.get("technologies", []),
    )


# =====================================
# 11. CALCULATE JOB MATCH
# =====================================

print(
    "\n========== JOB MATCHING =========="
)

start = time.perf_counter()

result = calculate_job_match(
    resume_sections,
    job,
    validated_skill_evidence=validation_result,
    job_skills=job_skills,
    experience_records=experience_records,
)

matching_time = (
    time.perf_counter() - start
)

print(
    "Matching completed:",
    round(matching_time, 2),
    "seconds",
)


# =====================================
# 12. DISPLAY MATCHING RESULTS
# =====================================

print(
    "\n========== RESUME MATCH RESULTS =========="
)

print(
    "Job:",
    job.title,
)

print(
    "\nOverall Match:",
    result["match_percentage"],
    "%",
)

print(
    "Skills Score:",
    result["skill_score"],
    "%",
)

print(
    "Experience Score:",
    result["experience_score"],
    "%",
)

print(
    "Weighted Relevant Experience:",
    result["candidate_experience_years"],
    "years",
)

print(
    "Total Calendar Employment Experience:",
    result["total_calendar_experience_years"],
    "years",
)

print(
    "Project Score:",
    result["project_score"],
    "%",
)


# -------------------------------------
# MATCHED SKILLS
# -------------------------------------

print("\nMatched Skills:")

for skill in result.get(
    "matched_skills",
    [],
):

    print(
        "-",
        skill,
    )


# -------------------------------------
# STRONGLY RELATED SKILLS
# -------------------------------------

print("\nStrongly related skills:")

for skill in result.get(
    "strongly_related_skills",
    [],
):

    print(
        "-",
        skill,
    )


# -------------------------------------
# PARTIALLY MATCHED SKILLS
# -------------------------------------

print("\nPartially matched skills:")

for skill in result.get(
    "partially_matched_skills",
    [],
):

    print(
        "-",
        skill,
    )


# -------------------------------------
# DETAILED SKILL MATCHING
# -------------------------------------

print("\nDetailed skill matching:")

for detail in result.get(
    "skill_match_details",
    [],
):

    print(detail)


# -------------------------------------
# MISSING SKILLS
# -------------------------------------

print("\nMissing Skills:")

for skill in result.get(
    "missing_skills",
    [],
):

    print(
        "-",
        skill,
    )


# =====================================
# 13. STRUCTURED EXPERIENCE RESULTS
# =====================================

print("\n========== EXPERIENCE MATCHING DETAILS ==========")

experience_details = safe_dict(
    result.get(
        "experience_details",
        {},
    )
)

if experience_details:

    print(
        "Target job:",
        experience_details.get("target_job"),
    )

    print(
        "Total employment records:",
        experience_details.get("total_records"),
    )

    print(
        "Total calendar experience:",
        experience_details.get("total_calendar_years"),
        "years",
    )

    print(
        "Weighted relevant experience:",
        experience_details.get("weighted_relevant_years"),
        "years",
    )

    print("\nEMPLOYMENT EVALUATIONS")

    for record in safe_list(
        experience_details.get(
            "evaluated_records",
            [],
        )
    ):

        print("\nJob title:", record.get("job_title"))

        print(
            "Company:",
            record.get("company"),
        )

        print(
            "Duration:",
            record.get("duration"),
        )

        print(
            "Duration in months:",
            record.get("duration_months"),
        )

        print(
            "Classification:",
            record.get("classification"),
        )

        print(
            "Relevance credit:",
            record.get(
                "relevance_credit",
                record.get("credit"),
            ),
        )

        print(
            "Relevance reason:",
            record.get("relevance_reason"),
        )

        print(
            "Matching evidence:",
            record.get("matching_evidence"),
        )

        print(
            "Missing or different areas:",
            record.get("missing_or_different_areas"),
        )

else:

    print(
        "Structured experience details are not available."
    )


# -------------------------------------
# WEIGHTED EXPERIENCE BREAKDOWN
# -------------------------------------

print("\n========== WEIGHTED EXPERIENCE BREAKDOWN ==========")

weighted_details = safe_dict(
    result.get(
        "weighted_experience_details",
        {},
    )
)

if weighted_details:

    print(
        "Total weighted relevant months:",
        weighted_details.get("total_weighted_relevant_months"),
    )

    print(
        "Total weighted relevant years:",
        weighted_details.get("total_weighted_relevant_years"),
    )

    print(
        "Unique calendar months:",
        weighted_details.get("unique_calendar_months"),
    )

    print(
        "Date-based weighted months:",
        weighted_details.get("date_based_weighted_months"),
    )

    print(
        "Undated weighted months:",
        weighted_details.get("undated_weighted_months"),
    )

    print("\nRecord breakdown:")

    for record in safe_list(
        weighted_details.get(
            "record_breakdown",
            [],
        )
    ):

        print(record)

else:

    print(
        "Weighted experience breakdown is not available."
    )


# -------------------------------------
# SUGGESTIONS
# -------------------------------------

print("\nSuggestions:")

for suggestion in result.get(
    "suggestions",
    [],
):

    print(
        "-",
        suggestion,
    )


# =====================================
# 14. EXECUTION SUMMARY
# =====================================

total_time = (
    text_extraction_time
    + parsing_time
    + llm_extraction_time
    + matching_time
)

print(
    "\n========== EXECUTION SUMMARY =========="
)

print(
    "Text extraction:",
    round(text_extraction_time, 2),
    "seconds",
)

print(
    "Section parsing:",
    round(parsing_time, 2),
    "seconds",
)

print(
    "LLM extraction:",
    round(llm_extraction_time, 2),
    "seconds",
)

print(
    "Job matching:",
    round(matching_time, 2),
    "seconds",
)

print(
    "Total execution:",
    round(total_time, 2),
    "seconds",
)

print(
    "\nRESUME MATCHING INTEGRATION TEST COMPLETED!"
)