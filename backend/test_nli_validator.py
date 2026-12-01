
from pprint import pprint

from app.services.nli_validator import validate_skill_evidence


test_cases = [
    {
        "skill": "Python",
        "evidence": "Developed backend applications using Python.",
        "context": "project",
        "source_verified": True,
    },
    {
        "skill": "Python",
        "evidence": "I have no experience using Python.",
        "context": "experience",
        "source_verified": True,
    },
    {
    "skill": "PostgreSQL",
    "evidence": "Worked with PostgreSQL databases.",
    "context": "experience",
    "source_verified": True,
    },
    {
    "skill": "PostgreSQL",
    "evidence": "Worked with Postgres databases.",
    "context": "experience",
    "source_verified": True,
    },
]


if __name__ == "__main__":

    results = validate_skill_evidence(test_cases)

    print("\nNLI VALIDATION RESULTS")
    print("=" * 60)

    for result in results:

        print("\nSkill:", result["skill"])
        print("Evidence:", result["evidence"])
        print("Hypothesis:", result["hypothesis"])
        print("Predicted:", result["predicted_label"])
        print("Status:", result["validation_status"])
        print("Entailment:", result["entailment_score"])
        print("Contradiction:", result["contradiction_score"])
        print("Neutral:", result["neutral_score"])

        print("-" * 60)
