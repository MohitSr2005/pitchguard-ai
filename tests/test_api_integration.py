"""API workflow tests with a local mock in place of the Gemini provider."""

from __future__ import annotations

from types import SimpleNamespace

import pymupdf
import pytest
from fastapi.testclient import TestClient

from backend.main import app
from backend.schemas.upload import BusinessClaim, ClaimAssessment, DeckAnalysisResponse
from backend.services.gemini_client import GeminiConfigurationError, GeminiRequestError
from backend.services.analysis_service import DeckAnalysisService
from backend.services.gemini_client import GeminiClientService


def pdf_bytes(*page_text: str) -> bytes:
    document = pymupdf.open()
    for text in page_text:
        page = document.new_page()
        page.insert_text((72, 72), text)
    output = document.tobytes()
    document.close()
    return output


class MockAnalysisService:
    def __init__(self, result: DeckAnalysisResponse | None = None, error: Exception | None = None):
        self.result = result or DeckAnalysisResponse(
            revenue_metrics=[], user_metrics=[], funding_ask=None, claims=[], extraction_warnings=[]
        )
        self.error = error
        self.calls: list[tuple[list, list]] = []

    def analyze(self, pages, warnings):
        self.calls.append((pages, warnings))
        if self.error:
            raise self.error
        return self.result


def test_health_reports_local_configuration_without_provider_call(monkeypatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "health-test-secret")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-health-test")

    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "application_name": "PitchGuard AI",
        "configured_model": "gemini-health-test",
        "service_availability": {
            "pdf_extraction": "available",
            "gemini": "configured",
            "report_storage": "available",
        },
    }
    assert "health-test-secret" not in response.text


def test_pdf_upload_returns_pagewise_text_and_warnings() -> None:
    document = pdf_bytes("First slide with readable startup content.", "Second slide with more content.")

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/upload",
            files={"file": ("deck.pdf", document, "application/pdf")},
        )

    assert response.status_code == 200
    body = response.json()
    assert body["page_count"] == 2
    assert [item["page_number"] for item in body["pages"]] == [1, 2]
    assert body["warnings"] == []


def test_complete_pdf_analysis_and_report_retrieval(monkeypatch) -> None:
    source_quote = "We charge a commission on each transaction."
    result = DeckAnalysisResponse(
        revenue_metrics=[],
        user_metrics=[],
        funding_ask=None,
        claims=[
            BusinessClaim(
                claim_text=source_quote,
                source_slide=1,
                supporting_quotation=source_quote,
                initial_evidence_assessment="ambiguous",
            )
        ],
        extraction_warnings=[],
        claim_assessments=[
            ClaimAssessment(
                claim="Claim A", source_slide=1, claim_evidence=source_quote,
                evidence_status="unsupported", explanation="No supporting evidence.", severity="medium",
            ),
            ClaimAssessment(
                claim="Claim B", source_slide=1, claim_evidence=source_quote,
                evidence_status="unverifiable", explanation="Cannot assess from this deck.", severity="low",
            ),
            ClaimAssessment(
                claim="Claim C", source_slide=1, claim_evidence=source_quote,
                evidence_status="partially_supported", explanation="Some evidence exists.", severity="low",
            ),
        ],
    )
    service = MockAnalysisService(result)
    monkeypatch.setattr("backend.api.routes.analysis.get_analysis_service", lambda: service)
    document = pdf_bytes(source_quote, "Product and business model details.")

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/analyze",
            files={"file": ("workflow.pdf", document, "application/pdf")},
        )
        assert response.status_code == 200
        report = response.json()
        retrieved = client.get(f"/api/v1/report/{report['analysis_id']}")

    assert report["filename"] == "workflow.pdf"
    assert report["page_count"] == 2
    assert report["analysis_summary"] == {
        "revenue_metric_count": 0,
        "user_metric_count": 0,
        "claim_count": 1,
        "claim_assessment_count": 3,
        "inconsistency_count": 0,
        "unsupported_claim_count": 1,
        "unverifiable_claim_count": 1,
    }
    assert retrieved.status_code == 200
    assert retrieved.json() == report
    assert len(service.calls) == 1
    assert [page.page_number for page in service.calls[0][0]] == [1, 2]


def test_invalid_pdf_is_rejected_before_analysis(monkeypatch) -> None:
    service = MockAnalysisService()
    monkeypatch.setattr("backend.api.routes.analysis.get_analysis_service", lambda: service)

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/analyze",
            files={"file": ("bad.pdf", b"not a PDF", "application/pdf")},
        )

    assert response.status_code == 422
    assert service.calls == []


def test_pdf_upload_over_twenty_megabytes_returns_413() -> None:
    oversized_pdf = b"%PDF-" + (b"x" * (20 * 1024 * 1024))

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/upload",
            files={"file": ("oversized.pdf", oversized_pdf, "application/pdf")},
        )

    assert response.status_code == 413
    assert response.json()["detail"] == "PDF exceeds the 20 MB upload limit."


def test_unknown_report_returns_404() -> None:
    with TestClient(app) as client:
        response = client.get("/api/v1/report/unknown-analysis-id")

    assert response.status_code == 404
    assert response.json()["detail"] == "Analysis report not found."


def test_gemini_configuration_failure_returns_503(monkeypatch) -> None:
    monkeypatch.setattr(
        "backend.api.routes.analysis.get_analysis_service",
        lambda: (_ for _ in ()).throw(GeminiConfigurationError("private details")),
    )

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/analyze",
            files={"file": ("deck.pdf", pdf_bytes("A readable pitch deck page."), "application/pdf")},
        )

    assert response.status_code == 503
    assert "private details" not in response.text


def test_batch_failure_returns_gateway_error_without_report(monkeypatch) -> None:
    message = "Analysis batch 2/2 (slides 4-6) failed: sanitized provider failure."
    monkeypatch.setattr(
        "backend.api.routes.analysis.get_analysis_service",
        lambda: MockAnalysisService(error=GeminiRequestError(message)),
    )

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/analyze",
            files={"file": ("deck.pdf", pdf_bytes("A readable pitch deck page."), "application/pdf")},
        )

    assert response.status_code == 502
    assert response.json()["detail"] == message


def test_evidence_validation_failure_returns_gateway_error(monkeypatch) -> None:
    class InvalidEvidenceModel:
        def generate_content(self, **_kwargs):
            return SimpleNamespace(
                parsed={
                    "revenue_metrics": [{
                        "amount": "$9M",
                        "currency": "USD",
                        "reporting_period": None,
                        "metric_type": "revenue",
                        "value_status": "actual",
                        "source_slide": 1,
                        "supporting_quotation": "Revenue was $9M.",
                        "is_ambiguous": False,
                    }],
                    "user_metrics": [],
                    "funding_ask": None,
                    "claims": [],
                    "extraction_warnings": [],
                },
                text=None,
            )

    gemini = GeminiClientService.__new__(GeminiClientService)
    gemini.client = SimpleNamespace(models=InvalidEvidenceModel())
    gemini.model = "mock-model"
    monkeypatch.setattr(
        "backend.api.routes.analysis.get_analysis_service",
        lambda: DeckAnalysisService(gemini),
    )

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/analyze",
            files={
                "file": (
                    "deck.pdf",
                    pdf_bytes("Revenue was $900k, not $9M."),
                    "application/pdf",
                )
            },
        )

    assert response.status_code == 502
    assert "invalid or unverifiable" in response.json()["detail"]


def test_json_page_analysis_contract_remains_available(monkeypatch) -> None:
    service = MockAnalysisService()
    monkeypatch.setattr("backend.api.routes.analysis.get_analysis_service", lambda: service)

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/analyze",
            json={
                "pages": [
                    {
                        "page_number": 3,
                        "extracted_text": "Page data supplied by a previous upload.",
                        "extraction_status": "ok",
                    }
                ]
            },
        )

    assert response.status_code == 200
    assert response.json()["page_count"] == 1
    assert service.calls[0][0][0].page_number == 3

