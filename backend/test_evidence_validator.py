
from app.services.evidence_validator import verify_skill_evidence


resume_text = """
Developed backend applications using Python and Django.
Created REST API endpoints and worked with PostgreSQL.
"""


test_evidence = [
    {
        "skill": "Python",
        "evidence": "Developed backend applications using Python and Django.",
        "context": "skills",
    },
    {
        "skill": "Django",
        "evidence": "Developed backend applications using Python and Django.",
        "context": "skills",
    },
    {
        "skill": "PostgreSQL",
        "evidence": "Worked with PostgreSQL professionally.",
        "context": "experience",
    },
]

result = verify_skill_evidence(
    resume_text,
    test_evidence,
)

print("VERIFIED EVIDENCE:")
for item in result:
    print(item)
