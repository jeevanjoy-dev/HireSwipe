
from app.services.experience_relevance_evaluator import (
    evaluate_employment_relevance,
)


experience_records = [
    {
        "job_title": "Python Backend Developer",
        "company": "ABC Technologies",
        "start_date": "January 2024",
        "end_date": "December 2024",
        "duration": "",
        "responsibilities": [
            "Developed backend services using Python and FastAPI",
            "Built REST APIs",
            "Worked with PostgreSQL",
            "Implemented authentication",
            "Collaborated with frontend developers",
        ],
        "technologies": [
            "Python",
            "FastAPI",
            "PostgreSQL",
            "REST APIs",
        ],
    },
    {
        "job_title": "Java Backend Developer",
        "company": "Tech Solutions",
        "start_date": "January 2023",
        "end_date": "December 2023",
        "duration": "",
        "responsibilities": [
            "Developed backend applications",
            "Built REST APIs",
            "Implemented business logic",
            "Worked with MySQL",
        ],
        "technologies": [
            "Java",
            "Spring Boot",
            "REST APIs",
            "MySQL",
        ],
    },
    {
        "job_title": "Frontend Developer",
        "company": "Creative Web Labs",
        "start_date": "June 2022",
        "end_date": "December 2022",
        "duration": "",
        "responsibilities": [
            "Developed frontend interfaces",
            "Integrated frontend applications with backend APIs",
            "Worked with JavaScript and React",
        ],
        "technologies": [
            "React",
            "JavaScript",
            "HTML",
            "CSS",
        ],
    },
    {
        "job_title": "Operations Coordinator",
        "company": "Global Services",
        "start_date": "January 2021",
        "end_date": "May 2022",
        "duration": "",
        "responsibilities": [
            "Managed daily business operations",
            "Handled customer requests",
            "Maintained operational records",
            "Prepared reports",
        ],
        "technologies": [],
    },
    {
        "job_title": "Python Developer Intern",
        "company": "Innovate Software",
        "start_date": "January 2025",
        "end_date": "March 2025",
        "duration": "",
        "responsibilities": [
            "Developed Python applications",
            "Built Django REST APIs",
            "Worked with PostgreSQL",
            "Fixed bugs",
            "Participated in code reviews",
        ],
        "technologies": [
            "Python",
            "Django",
            "REST APIs",
            "PostgreSQL",
        ],
    },
]


target_job = {
    "title": "Python Backend Developer",
    "description": """
    Develop and maintain backend applications using Python.
    Build REST APIs, implement business logic, work with
    relational databases and collaborate with frontend teams.
    """,
    "requirements": """
    Python, FastAPI or Django, REST APIs, PostgreSQL,
    backend development, database design and authentication.
    """,
}


if __name__ == "__main__":

    result = evaluate_employment_relevance(
        experience_records=experience_records,
        job=target_job,
    )

    print("\nEMPLOYMENT RELEVANCE RESULTS\n")

    for record in result["evaluated_records"]:

        print(
            f"\n{record['job_title']}"
        )

        print(
            "Classification:",
            record["classification"],
        )

        print(
            "Credit:",
            record["relevance_credit"],
        )

        print(
            "Reason:",
            record["relevance_reason"],
        )

        print(
            "Matching evidence:",
            record["matching_evidence"],
        )

        print(
            "Different areas:",
            record["missing_or_different_areas"],
        )
