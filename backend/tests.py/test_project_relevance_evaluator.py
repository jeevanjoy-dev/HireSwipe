
from app.services.project_relevance_evaluator import (
    evaluate_project_relevance,
)


# =========================================
# JOB INFORMATION
# =========================================

job_title = "Junior AI/ML Engineer"

job_description = """
Develop and evaluate machine learning models using Python.

Perform data preprocessing, feature engineering, model
training and performance evaluation.

Build deep learning models using TensorFlow or PyTorch.

Deploy and operationalize machine learning models
through REST APIs and production environments.

Work with structured datasets and improve model performance.
"""

job_requirements = [
    "Python",
    "Machine Learning",
    "Scikit-learn",
    "TensorFlow",
    "PyTorch",
    "Data preprocessing",
    "Feature engineering",
    "Model evaluation",
    "REST API development",
    "Machine learning deployment",
    "Production deployment",
]


# =========================================
# RESUME PROJECT SECTION
# =========================================
resume_projects = """
Project 1: Basic Customer Data Analysis

Developed a Python project using Pandas and NumPy to
analyse customer purchasing behaviour.

Cleaned customer datasets by removing duplicate records
and handling missing values.

Created visualizations using Matplotlib to understand
customer purchasing patterns.

Did not implement machine learning algorithms or train
predictive models.


Project 2: Basic Machine Learning Experiment

Implemented a simple Logistic Regression classifier
using Python and Scikit-learn.

Used an existing prepared dataset to train the classifier.

Experimented with different model configurations and
observed changes in prediction results.

Performed basic feature selection but did not implement
advanced feature engineering techniques.

The model evaluation was limited to observing prediction
outputs without conducting a complete performance analysis.


Project 3: Basic Model Testing

Saved a trained Scikit-learn model using Joblib.

Loaded the saved model and tested predictions locally
using sample customer records.

Did not develop a REST API or deploy the model
to a production environment.
"""

# =========================================
# RUN PROJECT EVALUATION
# =========================================

result = evaluate_project_relevance(
    resume_projects=resume_projects,
    job_title=job_title,
    job_description=job_description,
    job_requirements=job_requirements,
)


# =========================================
# DISPLAY RESULTS
# =========================================

print("\n" + "=" * 60)
print("PROJECT RELEVANCE TEST")
print("=" * 60)

print(
    f"\nProject score: "
    f"{result['project_score_percentage']}%"
)

print(
    f"Total criteria: "
    f"{result['total_criteria']}"
)

print("\n" + "-" * 60)

for item in result["evaluation_details"]:

    print(f"\nCriterion: {item['criterion']}")

    print(f"Classification: {item['classification']}")

    print(f"Credit: {item['credit']}")

    print(f"Evidence: {item['evidence']}")

    print(f"Explanation: {item['explanation']}")

    print("-" * 60)


# =========================================
# CLASSIFICATION SUMMARY
# =========================================

evaluations = result["evaluation_details"]

clearly_demonstrated = sum(
    1 for item in evaluations
    if item["classification"] == "clearly_demonstrated"
)

partially_demonstrated = sum(
    1 for item in evaluations
    if item["classification"] == "partially_demonstrated"
)

not_demonstrated = sum(
    1 for item in evaluations
    if item["classification"] == "not_demonstrated"
)


print("\nCLASSIFICATION SUMMARY")
print("=" * 60)

print("Clearly demonstrated:", clearly_demonstrated)
print("Partially demonstrated:", partially_demonstrated)
print("Not demonstrated:", not_demonstrated)

print("=" * 60)
