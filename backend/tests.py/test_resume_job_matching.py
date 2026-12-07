
from pprint import pprint

from app.services.resume_job_matching_service import match_resume_to_jobs


# =========================================
# TEST RESUME: PYTHON / DJANGO FRESHER
# =========================================

resume_sections = {
    "skills": """
        Python, Django, Django REST Framework,
        FastAPI, REST APIs, PostgreSQL,
        SQL, HTML, CSS, JavaScript,
        React, Git, GitHub
    """,

    "experience": """
        0-1 years of professional software development
        experience. Entry-level developer with practical
        project experience.
    """,

    "projects": """
        1. HireSwipe Recruitment Platform:
        Developed a recruitment platform using Python,
        FastAPI, SQLAlchemy, PostgreSQL and React.
        Implemented REST APIs, authentication,
        candidate profiles, job posting and job matching.

        2. Django Product Listing Application:
        Developed a product listing web application
        using Python and Django. Implemented product
        management, database integration and backend
        functionality.

        3. REST API Development:
        Built REST APIs using Python and FastAPI,
        with PostgreSQL database integration.
    """
}


# =========================================
# RESUME JOB MATCHING TEST
# =========================================

def test_resume_job_matching():

    results = match_resume_to_jobs(
        resume_sections=resume_sections,
        top_k=5,
        min_similarity=0.40,
    )

    print("\n========== RESUME JOB MATCHING RESULTS ==========")

    assert isinstance(results, list), "Results must be a list."

    if not results:
        print("No relevant jobs retrieved.")
        return

    for index, result in enumerate(results, start=1):

        print(f"\n{'=' * 55}")
        print(f"RANK: {index}")
        print(f"JOB: {result.get('job_title')}")

        print("\n--- MATCH SCORES ---")

        print(
            "Retrieval similarity:",
            result.get("retrieval_similarity")
        )

        print(
            "Detailed match:",
            result.get("match_percentage")
        )

        print("\n--- COMPLETE MATCH BREAKDOWN ---")

        # Display every field returned by calculate_job_match().
        # This avoids assuming the names of individual score keys.
        for key, value in result.items():

            if key in {
                "job_description",
                "job_requirements",
                "retrieval_similarity",
                "match_percentage",
            }:
                continue

            print(f"\n{key}:")
            pprint(value, sort_dicts=False)

    # =====================================
    # VERIFY FINAL RANKING
    # =====================================

    print("\n========== RANKING VALIDATION ==========")

    for index in range(len(results) - 1):

        current_score = results[index]["match_percentage"]
        next_score = results[index + 1]["match_percentage"]

        assert current_score >= next_score, (
            "Jobs are not sorted by detailed match percentage."
        )

    print("Ranking validation passed.")

    print("\nResume job matching test completed.")


if __name__ == "__main__":
    test_resume_job_matching()
