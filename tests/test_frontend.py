"""Frontend helpers handle API responses without exposing backend internals."""

import json

import pytest
import requests

from frontend.utils.api import APIError, _http_error_message, get_health
from frontend.utils.formatting import format_bytes, safe_download_name, serialize_report
from frontend.utils.validation import validate_analysis_report


def response(status: int, body: dict) -> requests.Response:
    result = requests.Response()
    result.status_code = status
    result._content = json.dumps(body).encode("utf-8")
    result.headers["Content-Type"] = "application/json"
    return result


def test_validate_analysis_response_shape() -> None:
    report = {
        "analysis_id": "report-id",
        "analysis_summary": {"claim_count": 1},
        "revenue_metrics": [],
        "user_metrics": [],
        "claims": [],
        "inconsistency_findings": [],
        "claim_assessments": [],
        "extraction_warnings": [],
    }

    assert validate_analysis_report(report) is report


def test_unexpected_analysis_response_is_rejected() -> None:
    with pytest.raises(ValueError, match="incomplete report"):
        validate_analysis_report({"analysis_id": "id", "analysis_summary": {}, "claims": []})


def test_formatting_helpers() -> None:
    assert format_bytes(1024 * 1024) == "1.0 MB"
    assert safe_download_name("../Airbnb deck.pdf") == "Airbnbdeck-analysis.json"


def test_json_download_serializes_the_complete_report() -> None:
    report = {
        "analysis_id": "id",
        "analysis_summary": {"claim_count": 1},
        "claims": [{"claim_text": "Exact claim", "source_slide": 7}],
        "claim_assessments": [{"evidence_status": "unsupported"}],
        "inconsistency_findings": [],
        "revenue_metrics": [],
        "user_metrics": [],
        "funding_ask": None,
        "extraction_warnings": [],
        "extra_future_api_field": {"kept": True},
    }

    assert json.loads(serialize_report(report)) == report


def test_backend_unavailable_message_does_not_leak_network_details(monkeypatch) -> None:
    def unavailable(*_args, **_kwargs):
        raise requests.ConnectionError("private host and request details")

    monkeypatch.setattr("frontend.utils.api.requests.get", unavailable)
    with pytest.raises(APIError, match="Check that the backend is running") as caught:
        get_health("http://127.0.0.1:8000")
    assert "private host" not in str(caught.value)


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        (413, "20 MB upload limit"),
        (415, "Only readable PDF"),
        (422, "PDF could not be opened"),
        (502, "could not complete this request"),
        (503, "not configured"),
    ],
)
def test_http_error_messages_are_actionable_and_sanitized(status: int, expected: str) -> None:
    message = _http_error_message(
        status,
        response(status, {"detail": "PDF could not be opened."}),
    )
    assert expected.casefold() in message.casefold()
    assert "Traceback" not in message
