import json
from pprint import pprint

from app.services.llm_resume_extractor import (
    extract_resume_information,
)


sample_resume = """
# ALEX THOMAS
**Software Developer**

Email: alex.thomas@example.com  
Phone: +91 98765 43210  
Location: Kochi, Kerala

## PROFESSIONAL SUMMARY

Software developer with experience in backend and frontend application development. Experienced in building REST APIs, working with relational databases and developing web applications. Interested in Python backend engineering and scalable software systems.

## TECHNICAL SKILLS

- **Languages:** Python, Java, JavaScript, SQL
- **Backend:** Django, FastAPI, Spring Boot, REST API
- **Frontend:** React, HTML, CSS
- **Databases:** PostgreSQL, MySQL, MongoDB
- **Tools:** Git, GitHub, Docker, Postman

## PROFESSIONAL EXPERIENCE

### 1. Python Backend Developer
**ABC Technologies | January 2024 – December 2024**

- Developed REST APIs using Python and FastAPI.
- Designed backend services for web applications.
- Integrated PostgreSQL databases with backend services.
- Implemented authentication and authorization.
- Collaborated with frontend developers to integrate APIs.

### 2. Java Backend Developer
**Tech Solutions Pvt Ltd | January 2023 – December 2023**

- Developed backend services using Java and Spring Boot.
- Designed and maintained REST API endpoints.
- Worked with MySQL databases and SQL queries.
- Implemented server-side business logic.
- Debugged backend application issues.

### 3. Frontend Developer
**Creative Web Labs | June 2022 – December 2022**

- Developed responsive user interfaces using React.
- Created reusable frontend components.
- Integrated frontend applications with REST APIs.
- Used JavaScript, HTML and CSS.
- Collaborated with backend developers during application development.

### 4. Operations Coordinator
**Global Services | January 2021 – May 2022**

- Managed daily business operations.
- Coordinated customer requests and service activities.
- Maintained operational records and documentation.
- Prepared daily operational reports.
- Communicated with customers to resolve service-related issues.

### 5. Python Developer Intern
**Innovate Software | January 2025 – March 2025**

- Assisted in developing backend features using Python.
- Created basic REST API endpoints using Django.
- Wrote SQL queries and worked with PostgreSQL.
- Fixed minor bugs in existing backend applications.
- Participated in code reviews with senior developers.

## PROJECTS

### Job Portal Application
- Developed a job portal using Django and PostgreSQL.
- Implemented user authentication and job listings.
- Created REST API endpoints for application management.

### E-commerce Dashboard
- Built a dashboard using React and FastAPI.
- Integrated frontend components with backend APIs.
- Implemented product management functionality.

## EDUCATION

**Bachelor of Computer Applications (BCA)**  
ABC College | 2018 – 2021

## CERTIFICATIONS

- Python Programming
- Web Development Fundamentals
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
    print(result["validation_results"])
    print("\nEXPERIENCE RECORDS:")
    print(
     json.dumps(
        result.get("experience_records", []),
        indent=4,
        ensure_ascii=False
    )
)

except Exception as error:
    print("\nRESUME EXTRACTION FAILED!")
    print(type(error).__name__, error)

