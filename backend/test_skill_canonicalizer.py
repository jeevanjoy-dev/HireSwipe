
from app.services.skill_canonicalizer import canonicalize_skills


test_evidence = [
    {
        "skill": "REST concepts",
        "evidence": "Used REST concepts in a project.",
        "context": "project",
        "source_verified": True,
    },
    {
        "skill": "REST principles",
        "evidence": "Followed REST principles.",
        "context": "project",
        "source_verified": True,
    },
    {
        "skill": "Basic REST APIs",
        "evidence": "Developed basic REST APIs.",
        "context": "experience",
        "source_verified": True,
    },
    {
        "skill": "Django",
        "evidence": "Developed an application using Django.",
        "context": "project",
        "source_verified": True,
    },
    {
        "skill": "Python",
        "evidence": "Developed the application using Python.",
        "context": "project",
        "source_verified": True,
    },
    {
        "skill": "Django Templates",
        "evidence": "Designed pages using Django templates.",
        "context": "project",
        "source_verified": True,
    },
]


results = canonicalize_skills(test_evidence)

print("\nSKILL CANONICALIZATION RESULTS\n")

for result in results:
    print("Canonical skill:", result["skill"])
    print("Original names:", result["source_names"])
    print("Evidence:", result["evidence"])
    print("-" * 60)
