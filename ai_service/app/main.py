
from fastapi import FastAPI
from app.routers.recommendations import router as recommendations_router

app = FastAPI(
    title="HireSwipe AI Service",
    description="Independent AI service for resume analysis and job matching.",
    version="1.0.0",
)

app.include_router(recommendations_router)

@app.get("/")
def root():
    return {
        "message": "HireSwipe AI Service is running",
        "status": "healthy",
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "ai_service",
    }

