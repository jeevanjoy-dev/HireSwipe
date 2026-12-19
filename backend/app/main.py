from fastapi import FastAPI
import app.models
from app.routers import auth
from app.routers import candidate
from app.routers import recruiter
from app.routers import company
from app.routers import job
from app.routers import application
from fastapi.middleware.cors import CORSMiddleware
from app.routers import savedjob
from app.routers import admin
from app.routers import job_report
from app.routers import resume_job_matching



app = FastAPI(
    title="HireSwipe API",
    description="Recruitment and career platform API",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "https://hire-swipe-five.vercel.app",
    "https://hire-swipe-git-main-hire-swipe.vercel.app",
    "https://hire-swipe-ofjg6dlbs-hire-swipe.vercel.app",

    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)

app.include_router(candidate.router)

app.include_router(recruiter.router)

app.include_router(company.router)

app.include_router(job.router)

app.include_router(application.router)

app.include_router(savedjob.router)

app.include_router(admin.router)

app.include_router(job_report.router)

app.include_router(resume_job_matching.router)






@app.get("/")
def root():
    """Return a basic response confirming that the API is running.

    Returns:
        dict: API status message.
    """
    return {"message": "HireSwipe API is running"}