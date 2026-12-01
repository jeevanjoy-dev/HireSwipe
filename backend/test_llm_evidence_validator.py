
from app.services.llm_evidence_validator import validate_skill_evidence


# =====================================
# 1. SAMPLE SKILL EVIDENCE
# =====================================

sample_evidence = [
    {
        "skill": "Python",
        "evidence": [
            {
                "text": "Developed backend applications using Python.",
                "context": "experience",
            }
        ],
        "source_verified": True,
    },
    {
        "skill": "PostgreSQL",
        "evidence": [
            {
                "text": "Worked with PostgreSQL databases.",
                "context": "experience",
            }
        ],
        "source_verified": True,
    },
    {
        "skill": "REST API",
        "evidence": [
            {
                "text": "Created API endpoints using FastAPI.",
                "context": "project",
            }
        ],
        "source_verified": True,
    },
    {
        "skill": "Java",
        "evidence": [
            {
                "text": "Developed backend applications using Python.",
                "context": "project",
            }
        ],
        "source_verified": True,
    },
    {
        "skill": "Django",
        "evidence": [
            {
                "text": "Developed a product listing application.",
                "context": "project",
            }
        ],
        "source_verified": False,
    },
]


# =====================================
# 2. SAMPLE RESUME SECTIONS
# =====================================

sample_sections = {
    "summary": "",

    "skills": "",

    "experience": """
        Developed backend applications using Python.
        Worked with PostgreSQL databases.
    """,

    "projects": """
        Created API endpoints using FastAPI.
        Developed backend applications using Python.
        Developed a product listing application.
    """,

    "education": "",

    "certifications": "",

    "achievements": "",

    "publications": "",

    "languages": "",

    "interests": "",
}


# =====================================
# 3. VALIDATE SKILL EVIDENCE
# =====================================

if __name__ == "__main__":

    validation_result = validate_skill_evidence(
        sample_evidence,
        sections=sample_sections,
    )


    # =====================================
    # 4. DISPLAY VALIDATION RESULTS
    # =====================================

    print("\nLLM EVIDENCE VALIDATION RESULTS")
    print("=" * 60)


    # -------------------------------------
    # SUPPORTED SKILLS
    # -------------------------------------

    supported_skills = validation_result.get(
        "supported_skills",
        [],
    )

    print("\nSUPPORTED SKILLS")
    print("=" * 60)

    for result in supported_skills:

        print(
            f"\nSkill: {result.get('skill')}"
        )

        print(
            "Supporting contexts:",
            result.get(
                "supporting_contexts",
                [],
            ),
        )

        print(
            "Original skill names:",
            result.get(
                "original_names",
                [],
            ),
        )

        print("Evidence:")

        for evidence_item in result.get(
            "evidence",
            [],
        ):

            print(
                "  -",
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

        print("-" * 60)


    # -------------------------------------
    # UNSUPPORTED SKILLS
    # -------------------------------------

    unsupported_skills = validation_result.get(
        "unsupported_skills",
        [],
    )

    print("\nUNSUPPORTED SKILLS")
    print("=" * 60)

    for result in unsupported_skills:

        print(
            f"\nSkill: {result.get('skill')}"
        )

        print(
            "Reason:",
            result.get(
                "reason",
                "",
            ),
        )

        print("-" * 60)


    # -------------------------------------
    # REJECTED EVIDENCE
    # -------------------------------------

    rejected_evidence = validation_result.get(
        "rejected_evidence",
        [],
    )

    print("\nREJECTED EVIDENCE")
    print("=" * 60)

    for item in rejected_evidence:

        print(item)

        print("-" * 60)


    # -------------------------------------
    # ALL RESULTS
    # -------------------------------------

    all_results = validation_result.get(
        "all_results",
        [],
    )

    print("\nALL VALIDATION RESULTS")
    print("=" * 60)

    for result in all_results:

        if not isinstance(result, dict):
            continue

        print(
            f"\nSkill: {result.get('skill')}"
        )

        print(
            "Status:",
            result.get(
                "status",
                "Not specified",
            ),
        )

        print(
            "Supporting contexts:",
            result.get(
                "supporting_contexts",
                [],
            ),
        )

        print(
            "Neutral contexts:",
            result.get(
                "neutral_contexts",
                [],
            ),
        )

        print(
            "Original names:",
            result.get(
                "original_names",
                [],
            ),
        )

        print("-" * 60)


    # =====================================
    # 5. COMPLETION
    # =====================================

    print(
        "\nVALIDATOR TEST SCRIPT COMPLETED!"
    )
