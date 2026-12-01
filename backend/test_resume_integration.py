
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
    r"C:\Users\User\Downloads\Jeevan_Joy_Junior_Software_Developer resume .pdf"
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
    llm_result.get(
        "skill_evidence",
        [],
    )
)

for item in skill_evidence:

    if not isinstance(item, dict):
        continue

    print(
        f"\nSkill: {item.get('skill')}"
    )

    print(
        "Source verified:",
        item.get("source_verified"),
    )

    evidence_items = safe_list(
        item.get(
            "evidence",
            [],
        )
    )

    for evidence_item in evidence_items:

        if isinstance(
            evidence_item,
            dict,
        ):

            print(
                "Evidence:",
                evidence_item.get(
                    "text",
                    "",
                ),
            )

            print(
                "Context:",
                evidence_item.get(
                    "context",
                    "",
                ),
            )

        else:

            print(
                "Evidence:",
                evidence_item,
            )


# =====================================
# 7. DISPLAY VALIDATION RESULTS
# =====================================

validation_result = safe_dict(
    llm_result.get(
        "validation_results",
        {},
    )
)

print(
    "\n========== LLM EVIDENCE VALIDATION =========="
)


supported_skills = safe_list(
    validation_result.get(
        "supported_skills",
        [],
    )
)

unsupported_skills = safe_list(
    validation_result.get(
        "unsupported_skills",
        [],
    )
)

rejected_evidence = safe_list(
    validation_result.get(
        "rejected_evidence",
        [],
    )
)


# -------------------------------------
# SUPPORTED SKILLS
# -------------------------------------

print("\nSUPPORTED SKILLS")

for item in supported_skills:

    if not isinstance(item, dict):
        continue

    print(
        f"\nSkill: {item.get('skill')}"
    )

    print(
        "Supporting contexts:",
        item.get(
            "supporting_contexts",
            [],
        ),
    )

    print(
        "Original skill names:",
        item.get(
            "original_names",
            [],
        ),
    )

    print("Evidence:")

    for evidence_item in safe_list(
        item.get(
            "evidence",
            [],
        )
    ):

        if isinstance(
            evidence_item,
            dict,
        ):

            print(
                " -",
                evidence_item.get(
                    "text",
                    "",
                ),
                "| Context:",
                evidence_item.get(
                    "context",
                    "",
                ),
            )


# -------------------------------------
# UNSUPPORTED SKILLS
# -------------------------------------

print("\nUNSUPPORTED SKILLS")

for item in unsupported_skills:

    if isinstance(
        item,
        dict,
    ):

        print(
            "\nSkill:",
            item.get("skill"),
        )

        print(
            "Reason:",
            item.get(
                "reason",
                "",
            ),
        )

    else:

        print(
            "-",
            item,
        )


# -------------------------------------
# REJECTED EVIDENCE
# -------------------------------------

print("\nREJECTED EVIDENCE")

for item in rejected_evidence:

    print(
        "-",
        item,
    )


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
# 10. CALCULATE JOB MATCH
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
# 11. DISPLAY MATCHING RESULTS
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
    "Experience Semantic Score:",
    result["experience_semantic_score"],
    "%",
)

print(
    "Numerical Experience Score:",
    result["numerical_experience_score"],
    "%",
)

print(
    "Candidate Experience:",
    result["candidate_experience_years"],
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

print("\nPartially matched skills:")
for skill in result.get("partially_matched_skills", []):
    print("-", skill)

print("\nDetailed skill matching:")
for detail in result.get("skill_match_details", []):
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
# 12. EXECUTION SUMMARY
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
    round(
        text_extraction_time,
        2,
    ),
    "seconds",
)

print(
    "Section parsing:",
    round(
        parsing_time,
        2,
    ),
    "seconds",
)

print(
    "LLM extraction:",
    round(
        llm_extraction_time,
        2,
    ),
    "seconds",
)

print(
    "Job matching:",
    round(
        matching_time,
        2,
    ),
    "seconds",
)

print(
    "Total execution:",
    round(
        total_time,
        2,
    ),
    "seconds",
)

print(
    "\nRESUME MATCHING INTEGRATION TEST COMPLETED!"
)
