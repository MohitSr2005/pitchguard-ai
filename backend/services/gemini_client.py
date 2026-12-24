"""Reusable Gemini client setup with environment-based configuration."""

from __future__ import annotations

import os
import random
import time
import logging
from datetime import datetime, timezone
from dataclasses import dataclass
from email.utils import parsedate_to_datetime
from typing import Any

from dotenv import load_dotenv
from google import genai
from google.genai import types

DEFAULT_GEMINI_MODEL = "gemini-3.8-flash"
RETRY_DELAYS_SECONDS = (2.0, 4.0, 8.0)
RETRY_JITTER_SECONDS = 0.25
MAX_RETRY_AFTER_SECONDS = 30.0
SAFE_PROVIDER_STATUSES = frozenset(
    {
        "INVALID_ARGUMENT",
        "UNAUTHENTICATED",
        "PERMISSION_DENIED",
        "NOT_FOUND",
        "RESOURCE_EXHAUSTED",
        "FAILED_PRECONDITION",
        "INTERNAL",
        "UNAVAILABLE",
        "DEADLINE_EXCEEDED",
    }
)
logger = logging.getLogger(__name__)


class GeminiConfigurationError(RuntimeError):
    """Raised when the Gemini client cannot be configured safely."""


class GeminiRequestError(RuntimeError):
    """Raised when Gemini cannot complete a request."""


@dataclass(frozen=True)
class GeminiSettings:
    api_key: str
    model: str = DEFAULT_GEMINI_MODEL
    timeout_seconds: float = 45.0

    @classmethod
    def from_environment(cls) -> "GeminiSettings":
        """Read Gemini settings without logging or exposing secret values."""
        load_dotenv()
        api_key = os.getenv("GEMINI_API_KEY", "").strip()
        if not api_key or api_key == "your_api_key_here":
            raise GeminiConfigurationError("Gemini API key is not configured.")
        model = os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip()
        if not model:
            model = DEFAULT_GEMINI_MODEL
        return cls(api_key=api_key, model=model)


def configured_model_name() -> str:
    """Return the configured model name without initializing a client."""
    load_dotenv()
    return os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip() or DEFAULT_GEMINI_MODEL


def gemini_is_configured() -> bool:
    """Check local configuration only; this does not contact Gemini."""
    load_dotenv()
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    return bool(api_key and api_key != "your_api_key_here")


class GeminiClientService:
    """Thin reusable wrapper around the google-genai client."""

    def __init__(self, settings: GeminiSettings, client: genai.Client | None = None):
        self.model = settings.model
        self.request_attempts = 0
        try:
            self.client = client or genai.Client(
                api_key=settings.api_key,
                http_options=types.HttpOptions(
                    timeout=int(settings.timeout_seconds * 1000),
                    # Keep retries in this service so SDK retries cannot multiply
                    # the bounded application retry budget.
                    retry_options=types.HttpRetryOptions(attempts=1),
                ),
            )
        except Exception as exc:
            raise GeminiConfigurationError("Gemini client could not be initialized.") from exc

    @staticmethod
    def _is_retryable(error: Exception) -> bool:
        """Retry only transient provider statuses and network timeouts."""
        status_code = getattr(error, "status_code", None)
        if status_code is None:
            status_code = getattr(error, "code", None)
        if status_code in {429, 500, 503, 504}:
            return True
        if isinstance(error, TimeoutError):
            return True
        return any(
            base.__name__ in {"Timeout", "TimeoutException", "ConnectTimeout", "ReadTimeout"}
            and base.__module__.startswith(("httpx", "httpcore", "httpcore2", "requests"))
            for base in type(error).__mro__
        )

    @staticmethod
    def _http_status_code(error: Exception) -> int | None:
        """Extract only a numeric HTTP status from common SDK error surfaces."""
        response = getattr(error, "response", None)
        for candidate in (
            getattr(error, "status_code", None),
            getattr(error, "code", None),
            getattr(response, "status_code", None),
        ):
            if isinstance(candidate, int) and 100 <= candidate <= 599:
                return candidate
        return None

    @staticmethod
    def _safe_provider_status(error: Exception) -> str | None:
        """Keep only known provider status enums; never log provider messages."""
        value = getattr(error, "status", None)
        if isinstance(value, str) and value.upper() in SAFE_PROVIDER_STATUSES:
            return value.upper()
        return None

    @staticmethod
    def _retry_after_seconds(error: Exception) -> float | None:
        """Read Retry-After from an SDK response and clamp it to 30 seconds."""
        response = getattr(error, "response", None)
        headers = getattr(error, "headers", None) or getattr(response, "headers", None)
        if not headers:
            return None
        retry_after = headers.get("Retry-After") or headers.get("retry-after")
        if retry_after is None:
            return None
        try:
            seconds = float(retry_after)
        except (TypeError, ValueError):
            try:
                retry_at = parsedate_to_datetime(str(retry_after))
                if retry_at.tzinfo is None:
                    retry_at = retry_at.replace(tzinfo=timezone.utc)
                seconds = (retry_at - datetime.now(timezone.utc)).total_seconds()
            except (TypeError, ValueError, OverflowError):
                return None
        return min(MAX_RETRY_AFTER_SECONDS, max(0.0, seconds))

    def generate_content(self, **request: Any) -> Any:
        """Call Gemini with at most three bounded retries for transient errors."""
        max_retries = len(RETRY_DELAYS_SECONDS)
        for attempt in range(max_retries + 1):
            try:
                self.request_attempts = getattr(self, "request_attempts", 0) + 1
                return self.client.models.generate_content(**request)
            except Exception as exc:
                if not self._is_retryable(exc):
                    status_code = self._http_status_code(exc)
                    provider_status = self._safe_provider_status(exc)
                    status_parts = []
                    if status_code is not None:
                        status_parts.append(f"HTTP {status_code}")
                    if provider_status is not None:
                        status_parts.append(provider_status)
                    status_detail = f" ({', '.join(status_parts)})" if status_parts else ""
                    exception_name = type(exc).__name__
                    is_connection_error = exception_name in {
                        "ConnectError",
                        "NetworkError",
                        "ProxyError",
                    }
                    error_kind = "network connection" if is_connection_error else (
                        "provider" if status_code is not None else "provider or SDK"
                    )
                    logger.error(
                        "Non-retryable Gemini failure (exception=%s.%s, http_status=%s, provider_status=%s).",
                        type(exc).__module__,
                        exception_name,
                        status_code if status_code is not None else "unavailable",
                        provider_status if provider_status is not None else "unavailable",
                    )
                    raise GeminiRequestError(
                        f"Gemini request failed due to a non-retryable {error_kind} error"
                        f"{status_detail}."
                    ) from None

                if attempt == max_retries:
                    status_code = getattr(exc, "status_code", None) or getattr(exc, "code", None)
                    failure_kind = (
                        f"HTTP {status_code}"
                        if status_code in {429, 500, 503, 504}
                        else "network timeout"
                    )
                    logger.error(
                        "Gemini request failed after %s attempts (%s).",
                        max_retries + 1,
                        type(exc).__name__,
                    )
                    raise GeminiRequestError(
                        f"Gemini request failed after 4 attempts due to a temporary {failure_kind}."
                    ) from None

                delay = RETRY_DELAYS_SECONDS[attempt] + random.uniform(
                    0.0, RETRY_JITTER_SECONDS
                )
                retry_after = self._retry_after_seconds(exc)
                if retry_after is not None:
                    delay = min(
                        MAX_RETRY_AFTER_SECONDS,
                        max(delay, retry_after),
                    )
                logger.warning(
                    "Transient Gemini failure (%s); retry %s/%s in %.2f seconds.",
                    type(exc).__name__,
                    attempt + 1,
                    max_retries,
                    delay,
                )
                time.sleep(delay)


def create_gemini_client() -> GeminiClientService:
    """Create a configured Gemini client service for one API request."""
    return GeminiClientService(GeminiSettings.from_environment())
