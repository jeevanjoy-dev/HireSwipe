
from collections import defaultdict
from datetime import date, datetime


# =========================================
# RELEVANCE CREDITS
# =========================================

RELEVANCE_CREDITS = {
    "equivalent": 1.00,
    "strongly_related": 0.75,
    "partially_related": 0.50,
    "unrelated": 0.00,
}


# =========================================
# MONTH UTILITIES
# =========================================



def _parse_month(value):
    """
    Convert a month value into (year, month).

    Supports:
        24289
        "2024-01"
        "2024-01-15"
        date(2024, 1, 15)
        datetime(2024, 1, 15)
        (2024, 1)
    """

    if value is None or isinstance(value, bool):
        return None

    # Integer month index from experience_duration.py
    if isinstance(value, int):

        if value <= 0:
            return None

        year, month_zero_based = divmod(value - 1, 12)

        return year, month_zero_based + 1

    if isinstance(value, (date, datetime)):
        return value.year, value.month

    if isinstance(value, tuple) and len(value) == 2:
        try:
            year, month = int(value[0]), int(value[1])

            if year < 1 or not 1 <= month <= 12:
                return None

            return year, month

        except (TypeError, ValueError):
            return None

    if isinstance(value, str):
        value = value.strip()

        for fmt in ("%Y-%m", "%Y-%m-%d"):
            try:
                parsed = datetime.strptime(value, fmt)
                return parsed.year, parsed.month
            except ValueError:
                continue

    return None



def _month_range(start_month, end_month):
    """
    Return all months between two dates inclusively.
    """

    months = []

    current_year, current_month = start_month
    end_year, end_month = end_month

    while (current_year, current_month) <= (end_year, end_month):

        months.append((current_year, current_month))

        if current_month == 12:
            current_year += 1
            current_month = 1
        else:
            current_month += 1

    return months


# =========================================
# RELEVANCE CREDIT
# =========================================

def _get_relevance_credit(record):
    """
    Read the relevance credit returned by the evaluator.

    Prefer the explicit credit value.
    Fall back to the classification label.
    """

    credit = record.get("credit")

    if credit is None:
        credit = record.get("relevance_credit")

    if credit is not None:
        try:
            credit = float(credit)
        except (TypeError, ValueError):
            raise ValueError(
                f"Invalid relevance credit: {credit}"
            )

    else:
        classification = str(
            record.get(
                "classification",
                ""
            )
        ).strip().lower()

        credit = RELEVANCE_CREDITS.get(classification)

        if credit is None:
            raise ValueError(
                f"Unknown relevance classification: {classification}"
            )

    if not 0.0 <= credit <= 1.0:
        raise ValueError(
            f"Relevance credit must be between 0 and 1: {credit}"
        )

    return credit


# =========================================
# WEIGHTED EXPERIENCE CALCULATOR
# =========================================

def calculate_weighted_relevant_experience(records):
    """
    Calculate relevant employment experience.

    Expected record structure:

    {
        "job_title": "Python Backend Developer",
        "duration_months": 12,
        "start_month": "2024-01",
        "end_month": "2024-12",
        "classification": "equivalent",
        "credit": 1.0
    }

    Overlapping employment periods:
        Each calendar month receives the highest relevance
        credit among the overlapping employment records.

    Records without date ranges:
        Their weighted durations are added separately because
        their overlap cannot be established.
    """

    if not isinstance(records, list):
        raise ValueError(
            "Employment records must be a list."
        )

    monthly_credits = defaultdict(float)

    undated_weighted_months = 0.0

    record_breakdown = []

    for index, record in enumerate(records):

        if not isinstance(record, dict):
            raise ValueError(
                f"Employment record {index} must be a dictionary."
            )

        credit = _get_relevance_credit(record)

        start_month = _parse_month(
            record.get("start_month")
        )

        end_month = _parse_month(
            record.get("end_month")
        )

        duration_months = record.get(
            "duration_months",
            0
        )

        try:
            duration_months = float(duration_months or 0)
        except (TypeError, ValueError):
            raise ValueError(
                f"Invalid duration for employment record {index}."
            )

        if duration_months < 0:
            raise ValueError(
                "Employment duration cannot be negative."
            )

        # ---------------------------------
        # DATE-BASED EXPERIENCE
        # ---------------------------------

        if start_month and end_month:

            if start_month > end_month:
                raise ValueError(
                    f"Start date is after end date for record {index}."
                )

            months = _month_range(
                start_month,
                end_month
            )

            # Each calendar month gets the highest
            # relevance credit among overlapping jobs.
            for month in months:

                monthly_credits[month] = max(
                    monthly_credits[month],
                    credit
                )

            calculated_months = len(months)

            record_breakdown.append({
                "job_title": record.get("job_title", ""),
                "duration_months": calculated_months,
                "credit": credit,
                "weighted_months_before_overlap": round(
                    calculated_months * credit,
                    2
                ),
                "date_based": True,
            })

        # ---------------------------------
        # DURATION-ONLY EXPERIENCE
        # ---------------------------------

        else:

            weighted_months = duration_months * credit

            undated_weighted_months += weighted_months

            record_breakdown.append({
                "job_title": record.get("job_title", ""),
                "duration_months": duration_months,
                "credit": credit,
                "weighted_months_before_overlap": round(
                    weighted_months,
                    2
                ),
                "date_based": False,
            })

    # =====================================
    # FINAL CALCULATION
    # =====================================

    date_based_weighted_months = sum(
        monthly_credits.values()
    )

    total_weighted_months = (
        date_based_weighted_months
        + undated_weighted_months
    )

    total_weighted_years = (
        total_weighted_months / 12
    )

    unique_calendar_months = len(monthly_credits)

    total_calendar_experience_months = (
        unique_calendar_months
    )

    return {
        "total_weighted_relevant_months": round(
            total_weighted_months,
            2
        ),

        "total_weighted_relevant_years": round(
            total_weighted_years,
            2
        ),

        "unique_calendar_months": (
            total_calendar_experience_months
        ),

        "date_based_weighted_months": round(
            date_based_weighted_months,
            2
        ),

        "undated_weighted_months": round(
            undated_weighted_months,
            2
        ),

        "record_breakdown": record_breakdown,
    }
