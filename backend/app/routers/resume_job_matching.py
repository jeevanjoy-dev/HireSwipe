
import httpx

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    status,
)

from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies.auth import get_current_user

from app.models.user import User
from app.models.candidate_profile import CandidateProfile
from app.models.recruiter_profile import RecruiterProfile
from app.models.job import Job

from app.services.file_storage import get_stored_file
from app.services.ai_service_client import get_ai_recommendations


router = APIRouter(
    prefix="/resume-job-matching",
    tags=["Resume Job Matching"],
)


# --------------------------------------------------
# GET RESUME-BASED JOB RECOMMENDATIONS
# --------------------------------------------------

@router.get("/recommendations")
async def get_resume_job_recommendations(
    top_k: int = Query(default=5, ge=1, le=20),
    min_similarity: float = Query(default=0.50, ge=0.0, le=1.0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    # Only candidates can access this endpoint.
    if current_user.role != "candidate":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only candidates can access resume job matching.",
        )

    # Get the candidate profile.
    candidate_profile = (
        db.query(CandidateProfile)
        .filter(
            CandidateProfile.user_id == current_user.id
        )
        .first()
    )

    if candidate_profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Candidate profile not found.",
        )

    # Check whether the candidate has uploaded a resume.
    if not candidate_profile.resume:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Please upload your resume before requesting job recommendations.",
        )

    # Retrieve resume bytes directly from Cloudflare R2.
    resume_bytes = get_stored_file(
        candidate_profile.resume
    )

    if not resume_bytes:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume file is empty. Please upload your resume again.",
        )

    # Use the original filename for PDF/DOCX extraction.
    filename = (
        candidate_profile.resume_filename
        or candidate_profile.resume.rsplit("/", 1)[-1]
    )

    # Retrieve eligible jobs and exclude blocked recruiters.
    jobs = (
        db.query(Job)
        .join(
            RecruiterProfile,
            Job.recruiter_id == RecruiterProfile.id,
        )
        .join(
            User,
            RecruiterProfile.user_id == User.id,
        )
        .filter(
            Job.is_active.is_(True),
            Job.moderation_status == "normal",
            User.is_blocked.is_(False),
        )
        .all()
    )

    if not jobs:
        return {
            "message": "No eligible jobs are currently available.",
            "total_recommendations": 0,
            "recommendations": [],
        }

    # Convert database jobs into the AI service input format.
    job_payload = [
        {
            "id": job.id,
            "title": job.title,
            "description": job.description or "",
            "requirements": job.requirements or "",
            "experience_min": job.experience_min,
            "experience_max": job.experience_max,
        }
        for job in jobs
    ]

    # Send resume and jobs to the Dockerized AI service.
    try:
        ai_result = await get_ai_recommendations(
            resume_bytes=resume_bytes,
            filename=filename,
            jobs=job_payload,
            top_k=top_k,
            min_similarity=min_similarity,
        )

    except httpx.TimeoutException:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="The AI service took too long to generate recommendations.",
        )

    except httpx.HTTPStatusError as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"The AI service returned an error (HTTP {e.response.status_code}).",
        )

    except httpx.RequestError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to connect to the AI service.",
        )

    # Return recommendations to the frontend.
    recommendations = ai_result.get("recommendations", [])

    return {
        "message": "Resume-based job recommendations generated successfully.",
        "total_recommendations": len(recommendations),
        "recommendations": recommendations,
    }
