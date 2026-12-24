"""FastAPI application entry point for PitchGuard AI."""

from fastapi import FastAPI

from backend.api.routes.analysis import router as analysis_router
from backend.api.routes.upload import router as upload_router
from backend.services.gemini_client import configured_model_name, gemini_is_configured

app = FastAPI(
    title="PitchGuard AI",
    description="Extract, analyze, and review startup pitch deck PDFs.",
    version="0.1.0",
)
app.include_router(upload_router, prefix="/api/v1")
app.include_router(analysis_router, prefix="/api/v1")


@app.get(
    "/health",
    tags=["health"],
    summary="Check local application and service configuration",
    description="Checks local configuration only and does not call the Gemini API.",
)
def health_check() -> dict[str, object]:
    """Report app identity, configured model, and local service availability."""
    gemini_configured = gemini_is_configured()
    return {
        "status": "ok" if gemini_configured else "degraded",
        "application_name": "PitchGuard AI",
        "configured_model": configured_model_name(),
        "service_availability": {
            "pdf_extraction": "available",
            "gemini": "configured" if gemini_configured else "not_configured",
            "report_storage": "available",
        },
    }
