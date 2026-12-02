
import pytest
from unittest.mock import MagicMock

from app.services import llm_service


def mock_groq_response(content):
    """Create a mocked Groq response."""
    response = MagicMock()
    response.choices[0].message.content = content
    return response


def test_generate_response_success(monkeypatch):
    """A valid response should return cleaned text."""

    client = MagicMock()

    client.chat.completions.create.return_value = (
        mock_groq_response("  Resume analysis completed.  ")
    )

    monkeypatch.setattr(
        llm_service,
        "get_groq_client",
        lambda: client,
    )

    result = llm_service.generate_response(
        messages=[
            {"role": "user", "content": "Analyze this resume"}
        ]
    )

    assert result == "Resume analysis completed."


def test_empty_response_raises_error(monkeypatch):
    """An empty response must not be accepted."""

    client = MagicMock()

    client.chat.completions.create.return_value = (
        mock_groq_response(None)
    )

    monkeypatch.setattr(
        llm_service,
        "get_groq_client",
        lambda: client,
    )

    with pytest.raises(RuntimeError, match="empty response"):
        llm_service.generate_response(
            messages=[
                {"role": "user", "content": "Analyze this resume"}
            ]
        )


def test_timeout_error_propagates(monkeypatch):
    """Timeout errors should propagate to the caller."""

    client = MagicMock()

    client.chat.completions.create.side_effect = TimeoutError(
        "Groq request timed out"
    )

    monkeypatch.setattr(
        llm_service,
        "get_groq_client",
        lambda: client,
    )

    with pytest.raises(TimeoutError):
        llm_service.generate_response(
            messages=[
                {"role": "user", "content": "Analyze this resume"}
            ]
        )


def test_api_error_propagates(monkeypatch):
    """API failures should not silently return a result."""

    client = MagicMock()

    client.chat.completions.create.side_effect = RuntimeError(
        "Groq API unavailable"
    )

    monkeypatch.setattr(
        llm_service,
        "get_groq_client",
        lambda: client,
    )

    with pytest.raises(RuntimeError, match="Groq API unavailable"):
        llm_service.generate_response(
            messages=[
                {"role": "user", "content": "Analyze this resume"}
            ]
        )


def test_missing_api_key_raises_error(monkeypatch):
    """Missing API key should prevent client creation."""

    # Clear any previously cached Groq client.
    llm_service.get_groq_client.cache_clear()

    # Remove the API key.
    monkeypatch.delenv("GROQ_API_KEY", raising=False)

    try:
        with pytest.raises(
            RuntimeError,
            match="GROQ_API_KEY is not configured",
        ):
            llm_service.get_groq_client()

    finally:
        # Clear the cache after the test.
        llm_service.get_groq_client.cache_clear()

def test_whitespace_response_raises_error(monkeypatch):
    """Whitespace-only responses must not be accepted."""

    client = MagicMock()

    client.chat.completions.create.return_value = (
        mock_groq_response("     ")
    )

    monkeypatch.setattr(
        llm_service,
        "get_groq_client",
        lambda: client,
    )

    with pytest.raises(RuntimeError, match="empty response"):
        llm_service.generate_response(
            messages=[
                {"role": "user", "content": "Analyze this resume"}
            ]
        )