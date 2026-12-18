
from pydantic import BaseModel, Field

class JobInput(BaseModel):
    id: int
    title: str
    description: str = ""
    requirements: str = ""
    experience_min: int | None = None
    experience_max: int | None = None

class RecommendationResponse(BaseModel):
    count: int
    recommendations: list[dict] = Field(default_factory=list)