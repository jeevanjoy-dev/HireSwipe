
import json
from pathlib import Path

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import ValidationError

from app.schemas.recommendation import (
    JobInput,
    RecommendationResponse,
)
from app.services.resume_job_matching_service import (
    analyze_resume_and_recommend_jobs,
)

router = APIRouter(
    prefix="/recommendations",
    tags=["Recommendations"],
)


@router.post("/", response_model=RecommendationResponse)
def recommend_jobs(
    resume: UploadFile = File(...),
    jobs: str = Form(...),
    top_k: int = Form(5, ge=1, le=20),
    min_similarity: float = Form(0.50, ge=0.0, le=1.0),
):
    # Validate resume format
    filename = resume.filename or ""
    extension = Path(filename).suffix.lower()

    if extension not in [".pdf", ".docx"]:
        raise HTTPException(
            status_code=400,
            detail="Only PDF and DOCX resumes are supported.",
        )

    # Read resume bytes
    resume_bytes = resume.file.read()

    if not resume_bytes:
        raise HTTPException(
            status_code=400,
            detail="Uploaded resume is empty.",
        )

    # Parse and validate jobs JSON
    try:
        jobs_data = json.loads(jobs)

        if not isinstance(jobs_data, list):
            raise ValueError("Jobs must be a JSON list.")

        validated_jobs = [
            JobInput.model_validate(job).model_dump()
            for job in jobs_data
        ]

    except (json.JSONDecodeError, ValidationError, ValueError) as exc:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid jobs data: {exc}",
        )

    # Run the AI recommendation pipeline
    try:
        recommendations = analyze_resume_and_recommend_jobs(
            resume_bytes=resume_bytes,
            filename=filename,
            jobs=validated_jobs,
            top_k=top_k,
            min_similarity=min_similarity,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        )

    return {
        "count": len(recommendations),
        "recommendations": recommendations,
    }
