
import json

from app.services.resume_parser import extract_resume_text
from app.services.resume_job_matching_service import (
    analyze_resume_and_recommend_jobs,
)


RESUME_PATH = (
    r"C:\Users\User\Downloads\sample_python_backend_developer_resume.pdf"
)


def test_complete_resume_job_pipeline():

    print("\n========== RESUME EXTRACTION ==========")

    # Stage 1: Extract text from the resume.
    resume_text = extract_resume_text(RESUME_PATH)

    assert resume_text.strip(), "Resume text extraction failed."

    print("Resume text extracted successfully.")
    print("Extracted characters:", len(resume_text))

    print("\n========== COMPLETE JOB MATCHING PIPELINE ==========")

    # Stage 2: Run extraction, validation, retrieval and matching.
    results = analyze_resume_and_recommend_jobs(
        resume_text=resume_text,
        top_k=5,
        min_similarity=0.40,
    )

    # Stage 3: Validate results.
    assert isinstance(results, list), "Expected a list of results."

    if not results:
        print("No jobs matched the retrieval criteria.")
        return

    assert all(
        "match_percentage" in job for job in results
    ), "Detailed match percentage missing."

    assert all(
        "retrieval_similarity" in job for job in results
    ), "Retrieval similarity missing."

    # Stage 4: Verify final ranking.
    scores = [
        job["match_percentage"]
        for job in results
    ]

    assert scores == sorted(scores, reverse=True), (
        "Results are not sorted by detailed match percentage."
    )

    print("\n========== FINAL JOB RECOMMENDATIONS ==========")

    for index, job in enumerate(results, start=1):

        print(f"\nRank: {index}")

        print(
            f"Job: {job.get('job_title')} | "
            f"Domain: {job.get('job_domain')} | "
            f"Retrieval similarity: {job.get('retrieval_similarity')}% | "
            f"Detailed match: {job.get('match_percentage')}%"
        )

        # Exclude basic job information.
        breakdown = {
            key: value
            for key, value in job.items()
            if key not in {
                "job_id",
                "job_title",
                "job_domain",
                "job_description",
                "job_requirements",
                "experience_min",
                "experience_max",
                "retrieval_similarity",
                "match_percentage",
            }
        }

        # Print the entire breakdown on one physical line.
        print(
            "Detailed breakdown:",
            json.dumps(
                breakdown,
                ensure_ascii=False,
                default=str,
            )
        )

    print("\nAll integration checks passed.")


if __name__ == "__main__":
    test_complete_resume_job_pipeline()
