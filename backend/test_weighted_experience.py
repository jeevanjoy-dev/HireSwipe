
from app.services.weighted_experience import (
    calculate_weighted_relevant_experience,
)
from app.services.weighted_experience import _parse_month


def test_weighted_relevant_experience():

    employment_records = [
        {
            "job_title": "Python Backend Developer",
            "start_month": "2024-01",
            "end_month": "2024-12",
            "duration_months": 12,
            "classification": "equivalent",
            "credit": 1.00,
        },
        {
            "job_title": "Java Backend Developer",
            "start_month": "2023-01",
            "end_month": "2023-12",
            "duration_months": 12,
            "classification": "strongly_related",
            "credit": 0.75,
        },
        {
            "job_title": "Frontend Developer",
            "start_month": "2022-06",
            "end_month": "2022-12",
            "duration_months": 7,
            "classification": "partially_related",
            "credit": 0.50,
        },
        {
            "job_title": "Operations Coordinator",
            "start_month": "2021-01",
            "end_month": "2022-05",
            "duration_months": 17,
            "classification": "unrelated",
            "credit": 0.00,
        },
        {
            "job_title": "Python Developer Intern",
            "start_month": "2025-01",
            "end_month": "2025-03",
            "duration_months": 3,
            "classification": "strongly_related",
            "credit": 0.75,
        },
    ]

    result = calculate_weighted_relevant_experience(
        employment_records
    )

    print("\nWEIGHTED EXPERIENCE RESULTS")

    print(
        "Unique calendar months:",
        result["unique_calendar_months"]
    )

    print(
        "Weighted relevant months:",
        result["total_weighted_relevant_months"]
    )

    print(
        "Weighted relevant years:",
        result["total_weighted_relevant_years"]
    )

    print("\nRECORD BREAKDOWN")

    for record in result["record_breakdown"]:
        print(record)

    assert result["unique_calendar_months"] == 51

    assert (
        result["total_weighted_relevant_months"]
        == 26.75
    )

    assert (
        result["total_weighted_relevant_years"]
        == 2.23
    )


if __name__ == "__main__":
    test_weighted_relevant_experience()




def test_integer_month_indexes():

    assert _parse_month(2024 * 12 + 1) == (2024, 1)

    assert _parse_month(2024 * 12 + 12) == (2024, 12)

    assert _parse_month(2025 * 12 + 1) == (2025, 1)


def test_existing_month_formats():

    assert _parse_month("2024-01") == (2024, 1)

    assert _parse_month("2024-12-15") == (2024, 12)

    assert _parse_month((2024, 6)) == (2024, 6)


def test_invalid_month_values():

    assert _parse_month(None) is None

    assert _parse_month(True) is None

    assert _parse_month(0) is None

    assert _parse_month("invalid") is None


if __name__ == "__main__":
    test_integer_month_indexes()
    test_existing_month_formats()
    test_invalid_month_values()

    print("All month parsing tests passed.")
