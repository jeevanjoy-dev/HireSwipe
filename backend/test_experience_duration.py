from datetime import date

from app.services.experience_duration import (
    calculate_employment_durations,
    calculate_unique_experience_months,
    calculate_unique_experience_years,
)


records = [
    {
        "job_title": "Python Backend Developer",
        "start_date": "January 2024",
        "end_date": "December 2024",
        "duration": "",
    },
    {
        "job_title": "Java Backend Developer",
        "start_date": "January 2023",
        "end_date": "December 2023",
        "duration": "",
    },
    {
        "job_title": "Frontend Developer",
        "start_date": "June 2022",
        "end_date": "December 2022",
        "duration": "",
    },
    {
        "job_title": "Operations Coordinator",
        "start_date": "January 2021",
        "end_date": "May 2022",
        "duration": "",
    },
    {
        "job_title": "Python Developer Intern",
        "start_date": "January 2025",
        "end_date": "March 2025",
        "duration": "",
    },
]

processed = calculate_employment_durations(
    records,
    reference_date=date(2026, 12, 3),
)

for record in processed:
    print(
        record["job_title"],
        record["duration_months"],
        record["duration_years"],
    )

print(
    "Unique experience months:",
    calculate_unique_experience_months(processed),
)

print(
    "Unique experience years:",
    calculate_unique_experience_years(processed),
)