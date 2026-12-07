from app.services.job_information_extractor import extract_job_information
from app.services.job_information_extractor import JobExtractionResult
from app.services.job_data_processor import process_job_data
from app.services.job_pipeline import process_job_pipeline
import numpy as np

from app.services.job_embedding_service import (
    prepare_job_embedding_text,
    generate_job_embedding,
)
from app.services.job_retrieval_service import (
    retrieve_jobs,
    build_job_embeddings
)



def test_job_retrieval():

    test_queries = [
        {
            "query": "Python backend developer",
            "expected_job": "Python Backend Developer",
        },
        {
            "query": "Machine learning engineer with Python",
            "expected_job": "AI/ML Engineer",
        },
        {
            "query": "React frontend developer",
            "expected_job": "Frontend React Developer",
        },
        {
            "query": "Data engineer working with SQL and pipelines",
            "expected_job": "Data Engineer",
        },
    ]

    print("\n========== JOB RETRIEVAL TEST ==========")

    for test_case in test_queries:

        query = test_case["query"]
        expected_job = test_case["expected_job"]

        results = retrieve_jobs(query=query, top_k=5)

        print(f"\nSearch query: {query}")
        print("Retrieved jobs:")

        for rank, job in enumerate(results, start=1):
            print(
                f"{rank}. {job['title']} "
                f"| Similarity: {job['similarity']:.4f}"
            )

        assert results, f"No jobs retrieved for: {query}"

        assert results[0]["title"] == expected_job, (
            f"Expected '{expected_job}' to rank first, "
            f"but got '{results[0]['title']}'"
        )

    print("\nAll job retrieval tests passed!")

    
def test_job_embedding_cache():

    # Start with an empty cache
    build_job_embeddings.cache_clear()

    # First call generates embeddings
    first_embeddings = build_job_embeddings()

    first_info = build_job_embeddings.cache_info()

    # Second call should reuse cached embeddings
    second_embeddings = build_job_embeddings()

    second_info = build_job_embeddings.cache_info()

    assert first_embeddings is second_embeddings

    assert first_info.misses == 1
    assert second_info.hits == 1

    print("\n========== JOB EMBEDDING CACHE TEST ==========")
    print("Cache hits:", second_info.hits)
    print("Cache misses:", second_info.misses)
    print("Embedding cache test passed!")


from app.services.job_retrieval_service import retrieve_jobs


def test_job_retrieval_filters():

    results = retrieve_jobs(
        query="Python backend developer",
        top_k=5,
        candidate_experience=2,
        job_domain="Backend Development",
    )

    print("\n========== FILTERED JOB RETRIEVAL ==========")

    for job in results:
        print(
            job["title"],
            "| Domain:", job["job_domain"],
            "| Experience:",
            job["experience_min"],
            "-",
            job["experience_max"],
            "| Similarity:",
            round(job["similarity"], 4),
        )

    # Every result must match the selected domain
    assert all(
        job["job_domain"] == "Backend Development"
        for job in results
    )

    # Every result must satisfy the experience range
    assert all(
        (job["experience_min"] is None
         or job["experience_min"] <= 2)
        and
        (job["experience_max"] is None
         or job["experience_max"] >= 2)
        for job in results
    )

    assert len(results) > 0

    print("\nJob retrieval filtering test passed!")

def test_job_retrieval_edge_cases():
    print("\n========== JOB RETRIEVAL EDGE CASES ==========")

    # Case 1: Fresher candidate
    results = retrieve_jobs(
        query="Python backend developer",
        candidate_experience=0,
        top_k=5
    )

    print("\nCase 1: Fresher candidate")
    for job in results:
        print(job["title"], job["experience_min"], job["experience_max"])

    assert all(
        job["experience_min"] == 0
        or job["experience_min"] is None
        for job in results
    ), "Fresher filter returned jobs requiring experience above zero"

    # Case 2: Candidate with 5 years of experience
    results = retrieve_jobs(
        query="Python backend developer",
        candidate_experience=5,
        top_k=5
    )

    print("\nCase 2: Candidate with 5 years")
    for job in results:
        print(job["title"], job["experience_min"], job["experience_max"])

    assert all(
        job["experience_max"] is None
        or job["experience_max"] >= 5
        for job in results
    ), "Experience filter returned an incompatible job"

    # Case 3: No matching domain
    results = retrieve_jobs(
        query="Quantum computing developer",
        job_domain="Quantum Computing",
        top_k=5
    )

    print("\nCase 3: No matching domain")
    print("Results:", results)

    assert len(results) == 0, "Expected no jobs for an unavailable domain"

    print("\nAll retrieval edge-case tests passed!")


def test_job_similarity_threshold():

    print("\n========== SIMILARITY THRESHOLD TEST ==========")

    # Test 1: Normal threshold
    results = retrieve_jobs(
        query="Python backend developer",
        min_similarity=0.40,
        top_k=5,
    )

    print("\nTest 1: Threshold 0.40")

    for job in results:
        print(
            job["title"],
            "Similarity:",
            round(job["similarity"], 4),
        )

    assert all(
        job["similarity"] >= 0.40
        for job in results
    )

    # Test 2: Strict threshold
    results = retrieve_jobs(
        query="Python backend developer",
        min_similarity=0.70,
        top_k=5,
    )

    print("\nTest 2: Threshold 0.70")

    for job in results:
        print(
            job["title"],
            "Similarity:",
            round(job["similarity"], 4),
        )

    assert all(
        job["similarity"] >= 0.70
        for job in results
    )

    # Test 3: Impossible threshold for this dataset
    results = retrieve_jobs(
        query="Python backend developer",
        min_similarity=1.0,
        top_k=5,
    )

    print("\nTest 3: Threshold 1.0")
    print("Results:", results)

    assert len(results) == 0

    print("\nAll similarity threshold tests passed!")

    # Test 4: Refined threshold
    results = retrieve_jobs(
        query="Python backend developer",
        min_similarity=0.45,
        top_k=5,
    )

    print("\nTest 4: Threshold 0.45")

    for job in results:
        print(
            job["title"],
            "Similarity:",
            round(job["similarity"], 4),
        )

    assert all(job["similarity"] >= 0.45 for job in results)

    assert not any(
        job["title"] == "Data Engineer"
        for job in results
    )

    print("Refined threshold test passed!")


def test_multiple_job_search_queries():

    print("\n========== MULTIPLE JOB SEARCH TESTS ==========")

    queries = [
        "Python backend developer",
        "Machine learning engineer with Python",
        "React frontend developer",
        "Data engineer working with SQL and pipelines",
    ]

    for query in queries:

        print(f"\nSearch query: {query}")

        results = retrieve_jobs(
            query=query,
            top_k=5,
            min_similarity=0.45,
        )

        for index, job in enumerate(results, start=1):
            print(
                f"{index}. {job['title']} | "
                f"Similarity: {job['similarity']:.4f}"
            )

        assert all(
            job["similarity"] >= 0.45
            for job in results
        )

    print("\nMultiple job search tests passed!")

      

if __name__ == "__main__":
    test_job_retrieval()
    test_job_embedding_cache()
    test_job_retrieval_filters()
    test_job_retrieval_edge_cases()
    test_job_similarity_threshold()
    test_multiple_job_search_queries()