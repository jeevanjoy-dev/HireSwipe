from app.services.skill_extractor import (
    extract_skill_evidence_from_resume
)

resume_sections = {
    "summary": (
        "Human Resources Executive with 2 years of experience "
        "supporting recruitment and employee administration."
    ),
    "skills": (
        "Talent Acquisition Support, Applicant Evaluation, "
        "Microsoft Excel, HRMS Data Entry."
    ),
    "experience": (
        "Reviewed incoming applications and shortlisted candidates "
        "against role requirements. Coordinated interview calendars "
        "and confirmed availability with applicants. Supported "
        "joining formalities by collecting documents and coordinating "
        "induction schedules. Updated employee records and tracked "
        "attendance and leave information."
    ),
    "education": (
        "Bachelor of Business Administration."
    ),
}

results = extract_skill_evidence_from_resume(resume_sections)

for item in results:
    print(item)