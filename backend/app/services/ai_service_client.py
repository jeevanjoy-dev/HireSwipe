
import json
import os
import mimetypes

import httpx


AI_SERVICE_URL = os.getenv(
    "AI_SERVICE_URL",
    "http://localhost:8001"
)


async def get_ai_recommendations(
    resume_bytes: bytes,
    filename: str,
    jobs: list[dict],
    top_k: int = 5,
    min_similarity: float = 0.50,
):
    """
    Send resume and eligible jobs to the Dockerized AI service.
    """

    content_type, _ = mimetypes.guess_type(filename)

    if content_type is None:
        content_type = "application/octet-stream"

    files = {
        "resume": (
            filename,
            resume_bytes,
            content_type,
        )
    }

    data = {
        "jobs": json.dumps(jobs),
        "top_k": str(top_k),
        "min_similarity": str(min_similarity),
    }

    timeout = httpx.Timeout(
        180.0,
        connect=10.0,
    )

    async with httpx.AsyncClient(timeout=timeout) as client:
        response = await client.post(
            f"{AI_SERVICE_URL.rstrip('/')}/recommendations/",
            files=files,
            data=data,
        )

        response.raise_for_status()

        return response.json()
