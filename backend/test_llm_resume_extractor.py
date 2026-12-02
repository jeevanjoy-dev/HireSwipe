
from pprint import pprint

from app.services.llm_resume_extractor import (
    extract_resume_information,
)


sample_resume = """
JEWEL THOMAS

PROFILE
BCA graduate interested in Python backend development.
Experienced in building web applications and working
with relational databases.

TECHNICAL EXPOSURE
Developed backend applications using Python and Django.
Created REST API endpoints and worked with PostgreSQL.
Used Git and GitHub for version control.

WORK HISTORY
Operations Coordinator at ABC Services.
Managed daily operations, coordinated customer requests,
maintained records and prepared operational reports.

SELECTED WORK
Developed a product listing web application using Django.
Implemented product display, database operations and
basic CRUD functionality.

ACADEMIC BACKGROUND
Bachelor of Computer Applications (BCA).
"""

try:
    result = extract_resume_information(sample_resume)

    print("\nLLM RESUME EXTRACTION SUCCESSFUL!")
    print("\nEXTRACTED SECTIONS:")
    pprint(result["sections"])

    print("\nSKILL EVIDENCE:")
    pprint(result["skill_evidence"])
    print("\nLLM EVIDENCE VALIDATION RESULTS:")
    print("\nLLM EVIDENCE VALIDATION RESULTS:")
    pprint(result["validation_results"])

except Exception as error:
    print("\nRESUME EXTRACTION FAILED!")
    print(type(error).__name__, error)
