
import re
from datetime import date, datetime


# =========================================
# DATE PARSING
# =========================================

DATE_FORMATS = [
    "%B %Y",       # January 2024
    "%b %Y",       # Jan 2024
    "%Y-%m",       # 2024-01
    "%m/%Y",       # 01/2024
    "%m-%Y",       # 01-2024
    "%Y/%m",       # 2024/01
    "%Y-%m-%d",    # 2024-01-15
    "%d-%m-%Y",    # 15-01-2024
    "%d/%m/%Y",    # 15/01/2024
    "%B %d, %Y",   # January 15, 2024
    "%b %d, %Y",   # Jan 15, 2024
]


def _parse_date(value):
    """
    Convert supported date strings into datetime.date.

    Returns None when the date cannot be parsed.
    """

    if not value or not isinstance(value, str):
        return None

    value = value.strip()

    if not value:
        return None

    for date_format in DATE_FORMATS:
        try:
            return datetime.strptime(
                value,
                date_format,
            ).date()

        except ValueError:
            continue

    return None


# =========================================
# STATED DURATION PARSING
# =========================================

def _parse_stated_duration(value):
    """
    Parse explicitly stated durations.

    Examples:
        1 year
        2 years
        6 months
        1 year 6 months

    Returns duration in months.
    """

    if not value or not isinstance(value, str):
        return None

    text = value.casefold()

    years_match = re.search(
        r"(\d+(?:\.\d+)?)\s*(?:years?|yrs?)",
        text,
    )

    months_match = re.search(
        r"(\d+(?:\.\d+)?)\s*months?",
        text,
    )

    years = (
        float(years_match.group(1))
        if years_match
        else 0
    )

    months = (
        float(months_match.group(1))
        if months_match
        else 0
    )

    if years_match is None and months_match is None:
        return None

    return round(
        years * 12 + months
    )


# =========================================
# EMPLOYMENT DURATION
# =========================================

def calculate_record_duration(
    record,
    reference_date=None,
):
    """
    Calculate the duration of one employment record.

    Priority:
        1. Start and end dates.
        2. Explicitly stated duration.

    Ongoing employment uses reference_date or today's date.

    Duration is calculated in calendar months,
    counting both the start and end month.

    Returns:
        Dictionary containing:
            duration_months
            duration_years
            start_month
            end_month
            duration_source
    """

    if reference_date is None:
        reference_date = date.today()

    start_value = record.get("start_date", "")
    end_value = record.get("end_date", "")

    start_date = _parse_date(start_value)

    ongoing = (
        isinstance(end_value, str)
        and end_value.strip().casefold()
        in {"present", "current", "ongoing"}
    )

    end_date = (
        reference_date
        if ongoing
        else _parse_date(end_value)
    )

    # Dates take priority over stated duration.
    if start_date and end_date:

        start_month = (
            start_date.year * 12
            + start_date.month
        )

        end_month = (
            end_date.year * 12
            + end_date.month
        )

        if end_month < start_month:
            return {
                "duration_months": None,
                "duration_years": None,
                "start_month": None,
                "end_month": None,
                "duration_source": "invalid_dates",
            }

        duration_months = (
            end_month - start_month + 1
        )

        return {
            "duration_months": duration_months,
            "duration_years": round(
                duration_months / 12,
                2,
            ),
            "start_month": start_month,
            "end_month": end_month,
            "duration_source": "dates",
        }

    # Fall back to stated duration only when dates
    # are unavailable or incomplete.
    stated_months = _parse_stated_duration(
        record.get("duration", "")
    )

    if stated_months is not None:

        return {
            "duration_months": stated_months,
            "duration_years": round(
                stated_months / 12,
                2,
            ),
            "start_month": None,
            "end_month": None,
            "duration_source": "stated_duration",
        }

    return {
        "duration_months": None,
        "duration_years": None,
        "start_month": None,
        "end_month": None,
        "duration_source": "unavailable",
    }


# =========================================
# PROCESS EMPLOYMENT RECORDS
# =========================================

def calculate_employment_durations(
    experience_records,
    reference_date=None,
):
    """
    Calculate duration information for every employment record.

    Original employment fields are preserved.

    Each record receives:
        duration_months
        duration_years
        start_month
        end_month
        duration_source
    """

    if not isinstance(experience_records, list):
        return []

    processed_records = []

    for record in experience_records:

        if not isinstance(record, dict):
            continue

        processed_record = record.copy()

        duration_info = calculate_record_duration(
            record,
            reference_date=reference_date,
        )

        processed_record.update(
            duration_info
        )

        processed_records.append(
            processed_record
        )

    return processed_records


# =========================================
# UNIQUE CALENDAR EXPERIENCE
# =========================================

def calculate_unique_experience_months(
    processed_records,
):
    """
    Calculate total unique calendar months across
    employment records.

    Overlapping date-based employment periods
    are counted only once.

    Records with duration only, but no usable dates,
    are not included in this calculation because
    their calendar overlap cannot be established.
    """

    months = set()

    for record in processed_records:

        start_month = record.get("start_month")
        end_month = record.get("end_month")

        if (
            start_month is None
            or end_month is None
        ):
            continue

        for month in range(
            start_month,
            end_month + 1,
        ):
            months.add(month)

    return len(months)


def calculate_unique_experience_years(
    processed_records,
):
    """
    Return unique date-based employment experience
    in years.
    """

    total_months = calculate_unique_experience_months(
        processed_records
    )

    return round(
        total_months / 12,
        2,
    )
