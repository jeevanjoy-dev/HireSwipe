import os
from functools import lru_cache

from dotenv import load_dotenv
from groq import Groq


load_dotenv()


MODEL_NAME = os.getenv(
    "GROQ_MODEL",
    "openai/gpt-oss-120b",
)


# =========================================
# GROQ CLIENT
# =========================================

@lru_cache(maxsize=1)
def get_groq_client() -> Groq:
    """
    Create and cache the Groq client.
    """

    api_key = os.getenv(
        "GROQ_API_KEY"
    )

    if not api_key:
        raise RuntimeError(
            "GROQ_API_KEY is not configured."
        )

    return Groq(
        api_key=api_key,
        timeout=60.0,
        max_retries=2,
    )


# =========================================
# LLM RESPONSE GENERATION
# =========================================

def generate_response(
    messages: list[dict],
    temperature: float = 0.2,
    max_completion_tokens: int = 2000,
) -> str:
    """
    Generate a response using the configured Groq model.

    Args:
        messages: Chat messages containing role and content.
        temperature: Controls response randomness.
        max_completion_tokens: Maximum generated tokens.

    Returns:
        Generated text response.
    """

    client = get_groq_client()

    response = client.chat.completions.create(
        model=MODEL_NAME,
        messages=messages,
        temperature=temperature,
        max_completion_tokens=max_completion_tokens,
    )

    content = response.choices[0].message.content

    if not isinstance(content, str) or not content.strip():
     raise RuntimeError(
        "Groq returned an empty response."
    )

    return content.strip()