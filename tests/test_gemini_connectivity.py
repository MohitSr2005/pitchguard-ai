"""Opt-in real Gemini API connectivity check (never mocked)."""

import os

import pytest
from backend.services.gemini_client import GeminiSettings, create_gemini_client


@pytest.mark.skipif(
    os.getenv("RUN_GEMINI_INTEGRATION") != "1",
    reason="Set RUN_GEMINI_INTEGRATION=1 to make a real Gemini API request.",
)
def test_real_gemini_connectivity() -> None:
    """Send the requested minimal prompt and print only Gemini's response."""
    client_service = create_gemini_client()
    assert client_service.model == GeminiSettings.from_environment().model
    response = client_service.generate_content(
        model=client_service.model,
        contents="Reply with OK",
        config={"temperature": 0},
    )
    text = (response.text or "").strip()
    print(f"Gemini model: {client_service.model}")
    print(f"Gemini response: {text}")
    assert text, "Gemini returned an empty response."
    assert "OK" in text.upper(), f"Unexpected Gemini response: {text}"
