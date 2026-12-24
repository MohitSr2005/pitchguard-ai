"""Mocked Gemini extraction tests with page-grounded temporary input data."""

import json
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from google.genai import errors as genai_errors
from httpx2 import ConnectError

from backend.main import app
from backend.schemas.upload import DeckAnalysisResponse, ExtractedPage
from backend.services.analysis_service import DeckAnalysisService, _validate_evidence_sources
from backend.services.gemini_client import (
    GeminiClientService,
    GeminiConfigurationError,
    GeminiRequestError,
    GeminiSettings,
)


def page(number: int, text: str) -> ExtractedPage:
    return ExtractedPage(
        page_number=number,
        extracted_text=text,
        extraction_status="ok",
    )


class MockModels:
    def __init__(self, response=None, error: Exception | None = None):
        self.response = response
        self.error = error
        self.call = None
        self.calls = 0
        self.requests = []

    def generate_content(self, **kwargs):
        self.calls += 1
        self.call = kwargs
        self.requests.append(kwargs)
        if isinstance(self.error, list):
            if self.error:
                raise self.error.pop(0)
        elif self.error:
            raise self.error
        if isinstance(self.response, list):
            return self.response.pop(0)
        return self.response


def service_for(response=None, error: Exception | None = None) -> tuple[DeckAnalysisService, MockModels]:
    models = MockModels(response=response, error=error)
    gemini = GeminiClientService.__new__(GeminiClientService)
    gemini.client = SimpleNamespace(models=models)
    gemini.model = "gemini-2.5-flash"
    return DeckAnalysisService(gemini), models


def test_extracts_revenue_users_funding_and_claim_with_source_quotes() -> None:
    source = (
        "Revenue: $1.2M ARR in 2024. We have 52,000 registered users. "
        "We are raising $3M Series A."
    )
    payload = {
        "revenue_metrics": [{
            "amount": "$1.2M", "currency": "USD", "reporting_period": "2024",
            "metric_type": "ARR", "value_status": "actual", "source_slide": 4,
            "supporting_quotation": "Revenue: $1.2M ARR in 2024.", "is_ambiguous": False,
        }],
        "user_metrics": [{
            "count": "52,000", "metric_type": "registered users", "source_slide": 4,
            "supporting_quotation": "We have 52,000 registered users.", "is_ambiguous": False,
        }],
        "funding_ask": {
            "amount": "$3M", "currency": "USD", "funding_stage": "Series A",
            "source_slide": 4, "supporting_quotation": "We are raising $3M Series A.",
            "is_ambiguous": False,
        },
        "claims": [{
            "claim_text": "The company has registered user adoption.", "source_slide": 4,
            "supporting_quotation": "We have 52,000 registered users.",
            "evidence_available_within_deck": [], "initial_evidence_assessment": "supported",
        }],
        "extraction_warnings": [],
    }
    service, _ = service_for(SimpleNamespace(parsed=payload, text=None))

    result = service.analyze([page(4, source)])

    assert result.revenue_metrics[0].source_slide == 4
    assert result.revenue_metrics[0].amount == "$1.2M"
    assert result.user_metrics[0].count == "52,000"
    assert result.funding_ask and result.funding_ask.funding_stage == "Series A"
    assert result.claims[0].supporting_quotation in source


def test_distinguishes_actual_and_projected_revenue() -> None:
    source = "Actual revenue was $500k in 2024; projected revenue is $2M in 2025."
    payload = {
        "revenue_metrics": [
            {"amount": "$500k", "currency": "USD", "reporting_period": "2024", "metric_type": "annual revenue", "value_status": "actual", "source_slide": 2, "supporting_quotation": "Actual revenue was $500k in 2024;", "is_ambiguous": False},
            {"amount": "$2M", "currency": "USD", "reporting_period": "2025", "metric_type": "annual revenue", "value_status": "projected", "source_slide": 2, "supporting_quotation": "projected revenue is $2M in 2025.", "is_ambiguous": False},
        ],
        "user_metrics": [], "funding_ask": None, "claims": [], "extraction_warnings": [],
    }
    service, _ = service_for(SimpleNamespace(parsed=payload, text=None))

    result = service.analyze([page(2, source)])

    assert [metric.value_status for metric in result.revenue_metrics] == ["actual", "projected"]
    assert result.funding_ask is None


def test_missing_metrics_return_empty_lists_and_null_funding() -> None:
    payload = {
        "revenue_metrics": [], "user_metrics": [], "funding_ask": None,
        "claims": [], "extraction_warnings": [],
    }
    service, _ = service_for(SimpleNamespace(parsed=payload, text=None))

    result = service.analyze([page(1, "Company overview only; no metrics or fundraising request.")])

    assert result.revenue_metrics == []
    assert result.user_metrics == []
    assert result.funding_ask is None


def test_preserves_source_slide_numbers_in_result() -> None:
    source = "Our paying customers grew to 1,200 in Q4."
    payload = {
        "revenue_metrics": [],
        "user_metrics": [{"count": "1,200", "metric_type": "paying customers", "source_slide": 9, "supporting_quotation": source, "is_ambiguous": False}],
        "funding_ask": None, "claims": [], "extraction_warnings": [],
    }
    service, _ = service_for(SimpleNamespace(parsed=payload, text=None))

    result = service.analyze([page(9, source)])

    assert result.user_metrics[0].source_slide == 9


def test_rejects_invalid_llm_output() -> None:
    service, _ = service_for(SimpleNamespace(parsed=None, text="not-json"))

    with pytest.raises(GeminiRequestError, match="invalid or unverifiable"):
        service.analyze([page(1, "A page with enough readable deck content.")])


def test_rejects_missing_required_output_fields() -> None:
    service, _ = service_for(SimpleNamespace(parsed={}, text=None))

    with pytest.raises(GeminiRequestError, match="invalid or unverifiable"):
        service.analyze([page(1, "A page with enough readable deck content.")])


def test_rejects_quote_that_is_not_exact_source_evidence() -> None:
    payload = {
        "revenue_metrics": [{"amount": "$9M", "currency": "USD", "reporting_period": None, "metric_type": "revenue", "value_status": "actual", "source_slide": 1, "supporting_quotation": "Revenue was $9M", "is_ambiguous": False}],
        "user_metrics": [], "funding_ask": None, "claims": [], "extraction_warnings": [],
    }
    service, _ = service_for(SimpleNamespace(parsed=payload, text=None))

    with pytest.raises(GeminiRequestError, match="invalid or unverifiable"):
        service.analyze([page(1, "Revenue was $900k, not $9M.")])


def test_evidence_matching_allows_whitespace_normalization_only() -> None:
    source = page(7, "REVENUE\n\n2008-‐2011\n10.6M  $20\n$200M")
    response = DeckAnalysisResponse.model_validate({
        "revenue_metrics": [{
            "amount": "$200M", "currency": "$", "reporting_period": "2008-‐2011",
            "metric_type": "revenue", "value_status": "ambiguous", "source_slide": 7,
            "supporting_quotation": "REVENUE 2008-‐2011 10.6M $20 $200M",
            "is_ambiguous": True,
        }],
        "user_metrics": [], "funding_ask": None, "claims": [], "extraction_warnings": [],
    })

    _validate_evidence_sources(response, [source])


def test_evidence_matching_rejects_changed_financial_tokens_and_invented_slides() -> None:
    page_data = page(7, "REVENUE\n$200M")
    changed_quote = DeckAnalysisResponse.model_validate({
        "revenue_metrics": [{
            "amount": "$200M", "currency": "$", "reporting_period": None,
            "metric_type": "revenue", "value_status": "ambiguous", "source_slide": 7,
            "supporting_quotation": "REVENUE $20M", "is_ambiguous": True,
        }],
        "user_metrics": [], "funding_ask": None, "claims": [], "extraction_warnings": [],
    })
    invented_slide = changed_quote.model_copy(update={
        "revenue_metrics": [changed_quote.revenue_metrics[0].model_copy(update={
            "source_slide": 8,
            "supporting_quotation": "REVENUE $200M",
        })]
    })

    with pytest.raises(ValueError, match="does not match"):
        _validate_evidence_sources(changed_quote, [page_data])
    with pytest.raises(ValueError, match="does not match"):
        _validate_evidence_sources(invented_slide, [page_data])


def test_evidence_matching_rejects_discontiguous_quote_with_omitted_values() -> None:
    page_data = page(7, "REVENUE\n2008-‐2011\n10.6M\n$20\n$200M")
    response = DeckAnalysisResponse.model_validate({
        "revenue_metrics": [{
            "amount": "$200M", "currency": "$", "reporting_period": "2008-‐2011",
            "metric_type": "revenue", "value_status": "ambiguous", "source_slide": 7,
            "supporting_quotation": "REVENUE 2008-‐2011 $200M", "is_ambiguous": True,
        }],
        "user_metrics": [], "funding_ask": None, "claims": [], "extraction_warnings": [],
    })

    with pytest.raises(ValueError, match="does not match"):
        _validate_evidence_sources(response, [page_data])


def test_wraps_provider_api_failures_without_leaking_error_text() -> None:
    service, _ = service_for(error=RuntimeError("private credential should not escape"))

    with pytest.raises(GeminiRequestError, match="non-retryable") as caught:
        service.analyze([page(1, "A page with enough readable deck content.")])

    assert "private credential" not in str(caught.value)


@pytest.mark.parametrize("status_code", [429, 500, 503, 504])
def test_retries_transient_http_error_then_succeeds(monkeypatch, status_code: int) -> None:
    transient = RuntimeError("temporary server failure")
    transient.status_code = status_code
    expected = SimpleNamespace(text="OK")
    service, models = service_for(response=expected, error=[transient])
    delays: list[float] = []
    monkeypatch.setattr("backend.services.gemini_client.time.sleep", delays.append)
    monkeypatch.setattr("backend.services.gemini_client.random.uniform", lambda low, high: 0.1)

    response = service.gemini.generate_content(model="test-model", contents="test")

    assert response is expected
    assert len(delays) == 1
    assert delays[0] == pytest.approx(2.1)
    assert models.call["contents"] == "test"


def test_repeated_503_stops_after_three_retries(monkeypatch) -> None:
    errors = []
    for _ in range(4):
        error = RuntimeError("temporary server failure")
        error.status_code = 503
        errors.append(error)
    service, models = service_for(error=errors)
    delays: list[float] = []
    monkeypatch.setattr("backend.services.gemini_client.time.sleep", delays.append)
    monkeypatch.setattr("backend.services.gemini_client.random.uniform", lambda low, high: 0.0)

    with pytest.raises(GeminiRequestError, match="after 4 attempts"):
        service.gemini.generate_content(model="test-model", contents="test")

    assert models.calls == 4
    assert delays == [2.0, 4.0, 8.0]


def test_repeated_504_stops_after_three_retries(monkeypatch) -> None:
    errors = []
    for _ in range(4):
        error = RuntimeError("gateway timeout")
        error.status_code = 504
        errors.append(error)
    service, models = service_for(error=errors)
    delays: list[float] = []
    monkeypatch.setattr("backend.services.gemini_client.time.sleep", delays.append)
    monkeypatch.setattr("backend.services.gemini_client.random.uniform", lambda low, high: 0.0)

    with pytest.raises(GeminiRequestError, match="after 4 attempts due to a temporary HTTP 504"):
        service.gemini.generate_content(model="test-model", contents="test")

    assert models.calls == 4
    assert delays == [2.0, 4.0, 8.0]


def test_retry_after_is_respected_and_capped(monkeypatch) -> None:
    error = RuntimeError("gateway timeout")
    error.status_code = 504
    error.response = SimpleNamespace(headers={"Retry-After": "45"})
    service, _ = service_for(response=SimpleNamespace(text="OK"), error=[error])
    delays: list[float] = []
    monkeypatch.setattr("backend.services.gemini_client.time.sleep", delays.append)
    monkeypatch.setattr("backend.services.gemini_client.random.uniform", lambda low, high: 0.0)

    response = service.gemini.generate_content(model="test-model", contents="test")

    assert response.text == "OK"
    assert delays == [30.0]


def test_retries_network_timeout_then_succeeds(monkeypatch) -> None:
    service, models = service_for(response=SimpleNamespace(text="OK"), error=[TimeoutError()])
    delays: list[float] = []
    monkeypatch.setattr("backend.services.gemini_client.time.sleep", delays.append)
    monkeypatch.setattr("backend.services.gemini_client.random.uniform", lambda low, high: 0.0)

    response = service.gemini.generate_content(model="test-model", contents="test")

    assert response.text == "OK"
    assert models.calls == 2
    assert delays == [2.0]


@pytest.mark.parametrize("status_code", [401, 404])
def test_does_not_retry_auth_or_invalid_model_errors(monkeypatch, status_code: int) -> None:
    error = RuntimeError("sensitive provider details must not escape")
    error.status_code = status_code
    service, models = service_for(error=error)
    monkeypatch.setattr(
        "backend.services.gemini_client.time.sleep",
        lambda _delay: pytest.fail("authentication error must not be retried"),
    )

    with pytest.raises(GeminiRequestError, match="non-retryable") as caught:
        service.gemini.generate_content(model="test-model", contents="test")

    assert "sensitive provider details" not in str(caught.value)
    assert models.call is not None


def test_sdk_invalid_argument_is_logged_safely_and_not_retried(monkeypatch, caplog) -> None:
    error = genai_errors.ClientError(
        400,
        {
            "error": {
                "code": 400,
                "status": "INVALID_ARGUMENT",
                "message": "private request detail must not be logged",
            }
        },
    )
    service, models = service_for(error=error)
    monkeypatch.setattr(
        "backend.services.gemini_client.time.sleep",
        lambda _delay: pytest.fail("HTTP 400 must not be retried"),
    )

    with pytest.raises(GeminiRequestError, match=r"HTTP 400, INVALID_ARGUMENT") as caught:
        service.gemini.generate_content(model="test-model", contents="test")

    assert models.calls == 1
    assert "private request detail" not in str(caught.value)
    assert "http_status=400" in caplog.text
    assert "provider_status=INVALID_ARGUMENT" in caplog.text
    assert "private request detail" not in caplog.text


def test_network_connect_error_is_reported_without_retry_or_http_status(monkeypatch, caplog) -> None:
    error = ConnectError("private endpoint and request details")
    service, models = service_for(error=error)
    monkeypatch.setattr(
        "backend.services.gemini_client.time.sleep",
        lambda _delay: pytest.fail("connection errors are not retried"),
    )

    with pytest.raises(GeminiRequestError, match="non-retryable network connection error") as caught:
        service.gemini.generate_content(model="test-model", contents="test")

    assert models.calls == 1
    assert "HTTP" not in str(caught.value)
    assert "ConnectError" in caplog.text
    assert "http_status=unavailable" in caplog.text
    assert "private endpoint" not in caplog.text


def test_missing_api_key_fails_configuration_without_exposure(monkeypatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "")

    with pytest.raises(GeminiConfigurationError, match="not configured"):
        GeminiSettings.from_environment()


def test_model_name_is_loaded_from_environment(monkeypatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-3.8-flash")

    assert GeminiSettings.from_environment().model == "gemini-3.8-flash"


def test_analysis_endpoint_uses_page_data_and_returns_structured_output(monkeypatch) -> None:
    payload = {"revenue_metrics": [], "user_metrics": [], "funding_ask": None, "claims": [], "extraction_warnings": []}
    service, _ = service_for(SimpleNamespace(parsed=payload, text=None))
    monkeypatch.setattr("backend.api.routes.analysis.get_analysis_service", lambda: service)

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/analyze",
            json={"pages": [{"page_number": 1, "extracted_text": "Deck text", "extraction_status": "ok"}]},
        )

    assert response.status_code == 200
    body = response.json()
    assert {key: body[key] for key in [*payload, "inconsistency_findings", "claim_assessments"]} == {
        **payload,
        "inconsistency_findings": [],
        "claim_assessments": [],
    }
    assert body["analysis_id"]
    assert body["page_count"] == 1
    assert body["filename"] == "provided-pages.json"


def empty_batch_response():
    return SimpleNamespace(
        parsed={
            "revenue_metrics": [],
            "user_metrics": [],
            "funding_ask": None,
            "claims": [],
            "extraction_warnings": [],
        },
        text=None,
    )


def test_eleven_pages_are_sent_as_four_batches_of_original_slides() -> None:
    service, models = service_for(response=empty_batch_response())
    pages = [page(number, f"Slide {number} has enough extracted business text.") for number in range(1, 12)]

    result = service.analyze(pages)

    assert result.revenue_metrics == []
    assert models.calls == 4
    grouped_slides = []
    for request in models.requests:
        encoded = request["contents"].split("\n", 1)[1]
        grouped_slides.append([item["page_number"] for item in json.loads(encoded)["pages"]])
    assert grouped_slides == [[1, 2, 3], [4, 5, 6], [7, 8, 9], [10, 11]]


def test_batch_merge_preserves_slide_numbers_and_revenue_classifications() -> None:
    first_source = "Actual annual revenue reached $1.2M in 2024."
    second_source = "Projected annual revenue is $2.5M for 2025."
    first = {
        "revenue_metrics": [{"amount": "$1.2M", "currency": "USD", "reporting_period": "2024", "metric_type": "annual revenue", "value_status": "actual", "source_slide": 2, "supporting_quotation": first_source, "is_ambiguous": False}],
        "user_metrics": [{"count": "10,000", "metric_type": "registered users", "source_slide": 3, "supporting_quotation": "We have 10,000 registered users today.", "is_ambiguous": False}],
        "funding_ask": None, "claims": [], "extraction_warnings": [],
    }
    second = {
        "revenue_metrics": [{"amount": "$2.5M", "currency": "USD", "reporting_period": "2025", "metric_type": "annual revenue", "value_status": "projected", "source_slide": 4, "supporting_quotation": second_source, "is_ambiguous": False}],
        "user_metrics": [], "funding_ask": {"amount": "$500k", "currency": "USD", "funding_stage": "Seed", "source_slide": 5, "supporting_quotation": "We are raising $500k at Seed.", "is_ambiguous": False},
        "claims": [], "extraction_warnings": [],
    }
    service, _ = service_for(response=[SimpleNamespace(parsed=first), SimpleNamespace(parsed=second)])
    pages = [
        page(1, "Company and market overview content."),
        page(2, first_source),
        page(3, "We have 10,000 registered users today."),
        page(4, second_source),
        page(5, "We are raising $500k at Seed."),
        page(6, "Closing summary and contact information."),
    ]

    result = service.analyze(pages)

    assert [(item.source_slide, item.value_status) for item in result.revenue_metrics] == [
        (2, "actual"), (4, "projected")
    ]
    assert result.user_metrics[0].source_slide == 3
    assert result.funding_ask and result.funding_ask.source_slide == 5


def test_batch_merge_removes_duplicate_metrics_and_claims() -> None:
    quote = "We have 10,000 registered users."
    revenue_quote = "Our actual ARR is $1M in 2024."
    duplicate = {
        "revenue_metrics": [{"amount": "$1M", "currency": "USD", "reporting_period": "2024", "metric_type": "ARR", "value_status": "actual", "source_slide": 1, "supporting_quotation": revenue_quote, "is_ambiguous": False}],
        "user_metrics": [{"count": "10,000", "metric_type": "registered users", "source_slide": 2, "supporting_quotation": quote, "is_ambiguous": False}],
        "funding_ask": None,
        "claims": [{"claim_text": "The company has 10,000 registered users.", "source_slide": 2, "supporting_quotation": quote, "evidence_available_within_deck": [], "initial_evidence_assessment": "supported"}],
        "extraction_warnings": [],
    }
    second_duplicate = {
        **duplicate,
        "revenue_metrics": [{**duplicate["revenue_metrics"][0], "source_slide": 4}],
        "user_metrics": [{**duplicate["user_metrics"][0], "source_slide": 5}],
        "claims": [{**duplicate["claims"][0], "source_slide": 5}],
    }
    service, _ = service_for(response=[SimpleNamespace(parsed=duplicate), SimpleNamespace(parsed=second_duplicate)])
    pages = [page(1, revenue_quote), page(2, quote), page(3, "Interim slide text with enough details."), page(4, revenue_quote), page(5, quote), page(6, "Closing slide with company contact details.")]

    result = service.analyze(pages)

    assert len(result.revenue_metrics) == 1
    assert len(result.user_metrics) == 1
    assert len(result.claims) == 1
    assert result.revenue_metrics[0].source_slide == 1
    assert result.user_metrics[0].source_slide == 2


def test_claims_from_multiple_batches_are_aggregated() -> None:
    first_quote = "Revenue increased 20% during the year."
    second_quote = "We serve 4,000 paying customers."
    first = {
        "revenue_metrics": [], "user_metrics": [], "funding_ask": None,
        "claims": [{
            "claim_text": "Revenue increased 20%.", "source_slide": 2,
            "supporting_quotation": first_quote, "evidence_available_within_deck": [],
            "initial_evidence_assessment": "ambiguous",
        }], "extraction_warnings": [],
    }
    second = {
        "revenue_metrics": [], "user_metrics": [], "funding_ask": None,
        "claims": [{
            "claim_text": "We serve 4,000 paying customers.", "source_slide": 5,
            "supporting_quotation": second_quote, "evidence_available_within_deck": [],
            "initial_evidence_assessment": "ambiguous",
        }], "extraction_warnings": [],
    }
    service, models = service_for(
        response=[SimpleNamespace(parsed=first), SimpleNamespace(parsed=second)]
    )
    pages = [
        page(1, "Company overview and product details."), page(2, first_quote),
        page(3, "Market and business model information."), page(4, "More product information."),
        page(5, second_quote), page(6, "Closing slide and contact details."),
    ]

    result = service.analyze(pages)

    assert models.calls == 2
    assert [(item.source_slide, item.supporting_quotation) for item in result.claims] == [
        (2, first_quote), (5, second_quote)
    ]
    assert {item.source_slide for item in result.claim_assessments} >= {2, 5}


def test_explicit_commission_claim_is_recovered_when_gemini_omits_it() -> None:
    quote = "We charge a 12% commission on each transaction."
    service, _ = service_for(response=empty_batch_response())

    result = service.analyze([page(7, f"Business model\n{quote}")])

    assert len(result.claims) == 1
    assert result.claims[0].claim_text == quote
    assert result.claims[0].source_slide == 7
    assert result.claims[0].supporting_quotation == quote
    assert any(item.claim == quote and item.source_slide == 7 for item in result.claim_assessments)


def test_failed_batch_reports_range_and_does_not_save_report(tmp_path) -> None:
    class FailSecondBatch:
        def __init__(self):
            self.calls = 0
            self.models = self

        def generate_content(self, **kwargs):
            self.calls += 1
            if self.calls == 2:
                failure = RuntimeError("private provider content")
                failure.status_code = 404
                raise failure
            return empty_batch_response()

    gemini = GeminiClientService.__new__(GeminiClientService)
    gemini.client = FailSecondBatch()
    gemini.model = "gemini-3.8-flash"
    service = DeckAnalysisService(gemini)
    report = tmp_path / "sample_analysis.json"
    pages = [page(number, f"Slide {number} contains extracted startup deck text.") for number in range(1, 7)]

    with pytest.raises(GeminiRequestError, match=r"batch 2/2 \(slides 4-6\)") as caught:
        service.analyze(pages, report_path=report)

    assert "private provider content" not in str(caught.value)
    assert not report.exists()


def test_successful_batched_report_is_valid_json_and_saved_atomically(tmp_path) -> None:
    service, _ = service_for(response=empty_batch_response())
    pages = [page(1, "First slide has startup overview details."), page(2, "Second slide has market details.")]
    report = tmp_path / "sample_analysis.json"

    result = service.analyze(pages, report_path=report)

    from backend.schemas.upload import DeckAnalysisResponse

    loaded = DeckAnalysisResponse.model_validate_json(report.read_text(encoding="utf-8"))
    assert loaded == result
    assert report.read_text(encoding="utf-8").startswith("{")


def test_analysis_pipeline_attaches_deterministic_inconsistency_findings() -> None:
    first_quote = "Actual annual revenue was $1M in 2024."
    second_quote = "Actual annual revenue was $1.2M in 2024."
    first_batch = {
        "revenue_metrics": [{"amount": "$1M", "currency": "USD", "reporting_period": "2024", "metric_type": "annual revenue", "value_status": "actual", "source_slide": 2, "supporting_quotation": first_quote, "is_ambiguous": False}],
        "user_metrics": [], "funding_ask": None, "claims": [], "extraction_warnings": [],
    }
    second_batch = {
        "revenue_metrics": [{"amount": "$1.2M", "currency": "USD", "reporting_period": "2024", "metric_type": "annual revenue", "value_status": "actual", "source_slide": 5, "supporting_quotation": second_quote, "is_ambiguous": False}],
        "user_metrics": [], "funding_ask": None, "claims": [], "extraction_warnings": [],
    }
    service, _ = service_for(response=[SimpleNamespace(parsed=first_batch), SimpleNamespace(parsed=second_batch)])
    pages = [
        page(1, "Startup overview and customer problem."), page(2, first_quote),
        page(3, "Product overview with supporting details."), page(4, "Market summary and competitors."),
        page(5, second_quote), page(6, "Closing slide and contact details."),
    ]

    result = service.analyze(pages)

    assert len(result.inconsistency_findings) == 1
    finding = result.inconsistency_findings[0]
    assert finding.first_evidence == first_quote
    assert finding.conflicting_evidence == second_quote
