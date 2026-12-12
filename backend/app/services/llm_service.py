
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

    api_key = os.getenv("GROQ_API_KEY")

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
    response_format: dict | None = None,
) -> str:
    """
    Generate a response using the configured Groq model.
    """

    client = get_groq_client()

    request_params = {
        "model": MODEL_NAME,
        "messages": messages,
        "temperature": temperature,
        "max_completion_tokens": max_completion_tokens,
        "reasoning_effort": "low",
        "include_reasoning": False,
    }

    if response_format is not None:
        request_params["response_format"] = response_format

    response = client.chat.completions.create(
        **request_params
    )

    if not response.choices:
        raise RuntimeError(
            "Groq returned no completion choices."
        )

    choice = response.choices[0]
    message = choice.message

    finish_reason = choice.finish_reason
    content = message.content

    # Diagnostic information
    print("\n========== GROQ RESPONSE DEBUG ==========")
    print("Model:", MODEL_NAME)
    print("Finish reason:", finish_reason)

    if response.usage:
        print(
            "Prompt tokens:",
            response.usage.prompt_tokens
        )
        print(
            "Completion tokens:",
            response.usage.completion_tokens
        )
        print(
            "Total tokens:",
            response.usage.total_tokens
        )

        details = getattr(
            response.usage,
            "completion_tokens_details",
            None,
        )

        if details:
            print(
                "Reasoning tokens:",
                getattr(details, "reasoning_tokens", None)
            )

    print("=========================================\n")

    # Detect token-limit termination
    if finish_reason == "length":
        raise RuntimeError(
            "Groq reached max_completion_tokens before "
            "completing the response. Check token usage "
            "and increase the completion budget."
        )

    if not isinstance(content, str) or not content.strip():
        raise RuntimeError(
            f"Groq returned empty content. "
            f"Finish reason: {finish_reason}"
        )

    return content.strip()




