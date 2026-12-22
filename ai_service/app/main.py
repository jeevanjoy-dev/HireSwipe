
from fastapi import FastAPI
from app.routers.recommendations import router as recommendations_router
from app.utils.memory_monitor import log_memory_usage

app = FastAPI(
    title="HireSwipe AI Service",
    description="Independent AI service for resume analysis and job matching.",
    version="1.0.0",
)


@app.on_event("startup")
async def startup_event():
    log_memory_usage("AI service startup")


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
