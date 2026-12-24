"""Complete PDF or extracted-page analysis and report retrieval endpoints."""

from __future__ import annotations

from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request, status
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool

from backend.api.routes.upload import extract_uploaded_pdf
from backend.schemas.upload import (
    AnalysisReport,
    AnalysisSummary,
    DeckAnalysisRequest,
    DeckAnalysisResponse,
    ExtractedPage,
)
from backend.services.analysis_service import DeckAnalysisService
from backend.services.gemini_client import (
    GeminiConfigurationError,
    GeminiRequestError,
    create_gemini_client,
)
from backend.services.report_store import report_store

router = APIRouter(tags=["analysis"])


def get_analysis_service() -> DeckAnalysisService:
    """Create the configured service; replaceable in route tests."""
    return DeckAnalysisService(create_gemini_client())


def _make_report(
    result: DeckAnalysisResponse,
    *,
    filename: str,
    page_count: int,
) -> AnalysisReport:
    report = AnalysisReport(
        **result.model_dump(),
        analysis_id=str(uuid4()),
        filename=filename,
        page_count=page_count,
        analysis_summary=AnalysisSummary(
            revenue_metric_count=len(result.revenue_metrics),
            user_metric_count=len(result.user_metrics),
            claim_count=len(result.claims),
            inconsistency_count=len(result.inconsistency_findings),
            claim_assessment_count=len(result.claim_assessments),
            unsupported_claim_count=sum(
                item.evidence_status == "unsupported" for item in result.claim_assessments
            ),
            unverifiable_claim_count=sum(
                item.evidence_status == "unverifiable" for item in result.claim_assessments
            ),
        ),
    )
    report_store.save(report)
    return report


async def _request_input(request: Request) -> tuple[list[ExtractedPage], list[str], str]:
    content_type = request.headers.get("content-type", "").casefold()
    if "application/json" in content_type:
        try:
            payload = DeckAnalysisRequest.model_validate(await request.json())
        except (ValidationError, ValueError) as exc:
            raise HTTPException(status_code=422, detail="Invalid page analysis request.") from exc
        return payload.pages, payload.extraction_warnings, "provided-pages.json"

    if "multipart/form-data" in content_type:
        try:
            form = await request.form()
        except Exception as exc:
            raise HTTPException(status_code=400, detail="Malformed multipart request.") from exc
        uploaded_file = form.get("file")
        if uploaded_file is None or not hasattr(uploaded_file, "read"):
            raise HTTPException(status_code=422, detail="A PDF file field named 'file' is required.")
        filename, extraction = await extract_uploaded_pdf(uploaded_file)
        return extraction.pages, extraction.warnings, filename

    raise HTTPException(
        status_code=415,
        detail="Send a PDF as multipart field 'file' or extracted pages as JSON.",
    )


@router.post(
    "/analyze",
    response_model=AnalysisReport,
    status_code=status.HTTP_200_OK,
    summary="Analyze a pitch deck PDF or previously extracted pages",
    description=(
        "Accepts a PDF upload (multipart field `file`) for the complete extraction and analysis "
        "workflow, or the existing page-preserving JSON request. Returns a validated report "
        "that can be retrieved with its analysis_id."
    ),
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "multipart/form-data": {
                    "schema": {
                        "type": "object",
                        "required": ["file"],
                        "properties": {"file": {"type": "string", "format": "binary"}},
                    }
                },
                "application/json": {
                    "schema": {"$ref": "#/components/schemas/DeckAnalysisRequest"}
                },
            },
        }
    },
    responses={
        404: {"description": "Report ID not found (retrieval endpoint)."},
        413: {"description": "PDF exceeds the 20 MB limit."},
        415: {"description": "Unsupported request or file type."},
        422: {"description": "Invalid, unreadable, empty, or password-protected PDF/request."},
        502: {"description": "Gemini failed or returned invalid/unverifiable analysis."},
        503: {"description": "Gemini is not configured."},
    },
)
async def analyze_deck(request: Request) -> AnalysisReport:
    """Extract and analyze a PDF, or analyze the legacy extracted-page payload."""
    pages, warnings, filename = await _request_input(request)
    try:
        service = get_analysis_service()
        result = await run_in_threadpool(service.analyze, pages, warnings)
        return _make_report(result, filename=filename, page_count=len(pages))
    except GeminiConfigurationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Gemini analysis is not configured.",
        ) from exc
    except GeminiRequestError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
    except ValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Analysis response failed schema validation.",
        ) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get(
    "/report/{analysis_id}",
    response_model=AnalysisReport,
    summary="Retrieve a completed analysis report",
    responses={404: {"description": "No completed report exists for this ID."}},
)
def get_report(analysis_id: str) -> AnalysisReport:
    """Return a previously completed report without exposing storage details."""
    report = report_store.get(analysis_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Analysis report not found.")
    return report
