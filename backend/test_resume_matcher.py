
from pathlib import Path
from types import SimpleNamespace

from app.services.resume_parser import extract_resume_text
from app.services.llm_resume_extractor import extract_resume_information
from app.services.skill_canonicalizer import canonicalize_skills
from app.services.skill_extractor import extract_skills
from app.services.resume_matcher import calculate_job_match


# =========================================
# SAMPLE RESUME PATH
# =========================================

SAMPLE_RESUME_PATH = Path(r"C:/Users/User/Downloads/Jeevan_Joy_Junior_Software_Developer resume .pdf")


# =========================================
# JOB DESCRIPTION
# =========================================

job = SimpleNamespace(

    id=101,

    title="Python Backend Developer",

    description="""
    We are looking for a Python Backend Developer
    to develop and maintain scalable backend applications.

    Responsibilities:

    Develop backend applications using Python and FastAPI.

    Design, implement and maintain REST APIs.

    Manage PostgreSQL databases and use SQLAlchemy
    for database operations.

    Implement secure authentication and authorization.

    Collaborate with frontend developers to integrate
    backend services.

    Work with Docker for application development
    and deployment.

    Develop reliable and maintainable software systems.
    """,

    requirements="""
    Python, FastAPI, PostgreSQL, SQLAlchemy,
    REST APIs, Docker, JWT Authentication.
    """,

    experience_min=2,
    experience_max=4,
)


# =========================================
# CONVERT VALIDATED EVIDENCE
# INTO CANONICALIZER INPUT FORMAT
# =========================================

def prepare_canonicalizer_input(supported_skills):

    entries = []

    for item in supported_skills:

        skill = item.get("skill")

        evidence_items = item.get("evidence", [])

        for evidence_item in evidence_items:

            if not isinstance(evidence_item, dict):
                continue

            evidence_text = evidence_item.get("text")
            context = evidence_item.get("context")

            if not skill or not evidence_text or not context:
                continue

            entries.append({

                "skill": skill,

                "evidence": evidence_text,

                "context": context,

                # The validator performs positive/negative
                # classification, not literal source verification.
                "source_verified": False

            })

    return entries


# =========================================
# COMPLETE RESUME-JOB MATCHING TEST
# =========================================

def test_resume_matching():

    # -------------------------------------
    # STAGE 1: READ RESUME
    # -------------------------------------

    assert SAMPLE_RESUME_PATH.exists(), (
        f"Sample resume not found: {SAMPLE_RESUME_PATH}"
    )

    resume_text = extract_resume_text(
        SAMPLE_RESUME_PATH
    )

    assert resume_text.strip(), (
        "Resume text extraction returned empty content."
    )

    print("\nResume text extracted successfully.")


    # -------------------------------------
    # STAGE 2: RESUME INFORMATION EXTRACTION
    # -------------------------------------

    resume_data = extract_resume_information(
        resume_text
    )

    resume_sections = resume_data["sections"]

    validation_results = resume_data["validation_results"]

    supported_skills = validation_results["supported_skills"]

    assert resume_sections, (
        "Resume section extraction returned no sections."
    )

    assert supported_skills, (
        "No supported skills were extracted from the resume."
    )

    print("\nResume sections extracted successfully.")

    print(
        "Supported skills:",
        len(supported_skills)
    )


    # -------------------------------------
    # STAGE 3: PREPARE CANONICALIZER INPUT
    # -------------------------------------

    canonicalizer_input = prepare_canonicalizer_input(
        supported_skills
    )

    assert canonicalizer_input, (
        "No evidence available for skill canonicalization."
    )


    # -------------------------------------
    # STAGE 4: SKILL CANONICALIZATION
    # -------------------------------------

    canonicalized_skills = canonicalize_skills(
        canonicalizer_input
    )

    assert canonicalized_skills, (
        "Skill canonicalization returned no skills."
    )

    print("\nCanonicalization completed.")

    print(
        "Canonicalized skills:",
        len(canonicalized_skills)
    )


    # -------------------------------------
    # STAGE 5: JOB SKILL EXTRACTION
    # -------------------------------------

    job_skills = extract_skills(
        job.requirements
    )

    assert job_skills, (
        "Job skill extraction returned no skills."
    )

    print("\nJob skill extraction completed.")

    print("Extracted job skills:")

    for skill in job_skills:
        print("-", skill)


    # -------------------------------------
    # STAGE 6: RESUME-JOB MATCHING
    # -------------------------------------

    result = calculate_job_match(

        resume_sections=resume_sections,

        job=job,

        validated_skill_evidence={
            "supported_skills": canonicalized_skills
        },

        job_skills=job_skills

    )


    # =====================================
    # DISPLAY RESULTS
    # =====================================

    print("\n========================================")
    print("       HIRESWIPE RESUME MATCHING")
    print("========================================")

    print("\nJob:", job.title)

    print("\nCANDIDATE EXPERIENCE:")

    print(
        result["candidate_experience_years"],
        "years"
    )

    print("\nEXPERIENCE REQUIRED:")

    print(
        job.experience_min,
        "-",
        job.experience_max,
        "years"
    )

    print("\n----------------------------------------")
    print("SCORE BREAKDOWN")
    print("----------------------------------------")

    print(
        "Technical Skills:",
        result["skill_score"],
        "%"
    )

    print(
        "Experience Semantic:",
        result["experience_semantic_score"],
        "%"
    )

    print(
        "Numerical Experience:",
        result["numerical_experience_score"],
        "%"
    )

    print(
        "Combined Experience:",
        result["experience_score"],
        "%"
    )

    print(
        "Project Similarity:",
        result["project_score"],
        "%"
    )

    print("\n========================================")

    print(
        "FINAL MATCH:",
        result["match_percentage"],
        "%"
    )

    print("========================================")


    # -------------------------------------
    # MATCHED SKILLS
    # -------------------------------------

    print("\nMATCHED SKILLS:")

    for skill in result["matched_skills"]:
        print("-", skill)


    # -------------------------------------
    # PARTIALLY MATCHED SKILLS
    # -------------------------------------

    print("\nPARTIALLY MATCHED SKILLS:")

    for skill in result["partially_matched_skills"]:
        print("-", skill)


    # -------------------------------------
    # MISSING SKILLS
    # -------------------------------------

    print("\nMISSING SKILLS:")

    for skill in result["missing_skills"]:
        print("-", skill)


    # -------------------------------------
    # MATCH DETAILS
    # -------------------------------------

    print("\nMATCH DETAILS:")

    for detail in result["skill_match_details"]:

        print(
            f"{detail['resume_skill']} -> "
            f"{detail['job_skill']} | "
            f"{detail['relationship']} | "
            f"Credit: {detail['credit']}"
        )


    # -------------------------------------
    # SUGGESTIONS
    # -------------------------------------

    print("\nSUGGESTIONS:")

    for suggestion in result["suggestions"]:
        print("-", suggestion)


    # =====================================
    # VALIDATION
    # =====================================

    assert 0 <= result["match_percentage"] <= 100

    assert result["skill_score"] is not None

    assert 0 <= result["skill_score"] <= 100

    assert result["experience_semantic_score"] is not None

    assert result["project_score"] is not None

    assert isinstance(result["matched_skills"], list)

    assert isinstance(result["missing_skills"], list)

    assert isinstance(result["partially_matched_skills"], list)

    assert len(result["matched_skills"]) + len(
        result["partially_matched_skills"]
    ) + len(result["missing_skills"]) == len(job_skills)

    print("\nALL RESUME MATCHING INTEGRATION TESTS PASSED!")


if __name__ == "__main__":
    test_resume_matching()
