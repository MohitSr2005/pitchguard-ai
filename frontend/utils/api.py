"""HTTP client for the existing FastAPI endpoints."""

from __future__ import annotations

from typing import Any

import requests

HEALTH_TIMEOUT_SECONDS = 3.0
ANALYSIS_TIMEOUT_SECONDS = 300.0


class APIError(RuntimeError):
    """Safe, user-facing API failure without request or credential details."""


def get_health(base_url: str) -> dict[str, Any]:
    try:
        response = requests.get(f"{base_url}/health", timeout=HEALTH_TIMEOUT_SECONDS)
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError) as exc:
        raise APIError("Could not reach the PitchGuard API. Check that the backend is running.") from exc
    if not isinstance(payload, dict):
        raise APIError("The backend returned an unexpected health response.")
    return payload


def analyze_pdf(base_url: str, filename: str, content: bytes) -> dict[str, Any]:
    """Submit a PDF to the complete analysis endpoint."""
    try:
        response = requests.post(
            f"{base_url}/api/v1/analyze",
            files={"file": (filename, content, "application/pdf")},
            timeout=ANALYSIS_TIMEOUT_SECONDS,
        )
    except requests.Timeout as exc:
        raise APIError("Analysis timed out while waiting for the backend. Try again or use a smaller deck.") from exc
    except requests.ConnectionError as exc:
        raise APIError("Could not connect to the analysis service. Check that the backend is running.") from exc
    except requests.RequestException as exc:
        raise APIError("The analysis request could not be sent. Please try again.") from exc

    if not response.ok:
        raise APIError(_http_error_message(response.status_code, response))
    try:
        payload = response.json()
    except ValueError as exc:
        raise APIError("The backend returned an unreadable analysis response.") from exc
    if not isinstance(payload, dict):
        raise APIError("The backend returned an unexpected analysis response.")
    return payload


def _http_error_message(status_code: int, response: requests.Response) -> str:
    detail = None
    try:
        value = response.json().get("detail")
        if isinstance(value, str):
            detail = value
    except (ValueError, AttributeError):
        pass
    if status_code == 413:
        return "This PDF exceeds the 20 MB upload limit. Choose a smaller file."
    if status_code == 415:
        return "Only readable PDF files are accepted."
    if status_code == 422:
        return detail or "The PDF could not be validated. Check the file and try again."
    if status_code == 503:
        return "The AI analysis service is not configured on the backend."
    if status_code == 502:
        return "The analysis service could not complete this request. Please try again later."
    if 400 <= status_code < 500:
        return detail or f"The request was rejected by the backend (HTTP {status_code})."
    return f"The backend encountered a service error (HTTP {status_code}). Please try again later."
