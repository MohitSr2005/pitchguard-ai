"""Schemas for PDF upload and extraction responses."""

from typing import Literal

from pydantic import BaseModel, Field


class ExtractedPage(BaseModel):
    """Extraction result for one one-indexed PDF page."""

    page_number: int = Field(ge=1, description="One-indexed PDF page number")
    extracted_text: str
    extraction_status: Literal["ok", "insufficient_text", "empty"]
    warning: str | None = None


class PDFExtractionResponse(BaseModel):
    """Page-preserving result returned after a PDF upload."""

    filename: str
    page_count: int = Field(ge=1)
    pages: list[ExtractedPage]
    warnings: list[str] = Field(default_factory=list)


class DeckAnalysisRequest(BaseModel):
    """Page-preserving extraction data submitted for structured analysis."""

    pages: list[ExtractedPage] = Field(min_length=1)
    extraction_warnings: list[str] = Field(default_factory=list)


class EvidenceReference(BaseModel):
    """An exact quotation from a page that supports or contextualizes a claim."""

    source_slide: int = Field(ge=1)
    quotation: str = Field(min_length=1)


class RevenueMetric(BaseModel):
    """A revenue value explicitly stated in the deck."""

    amount: str = Field(min_length=1)
    currency: str | None = None
    reporting_period: str | None = None
    metric_type: str = Field(min_length=1)
    value_status: Literal["actual", "projected", "targeted", "ambiguous"]
    source_slide: int = Field(ge=1)
    supporting_quotation: str = Field(min_length=1)
    is_ambiguous: bool = False


class UserMetric(BaseModel):
    """A clearly identified user or customer count from the deck."""

    count: str = Field(min_length=1)
    metric_type: str = Field(min_length=1)
    source_slide: int = Field(ge=1)
    supporting_quotation: str = Field(min_length=1)
    is_ambiguous: bool = False


class FundingAsk(BaseModel):
    """An explicitly requested investment amount."""

    amount: str = Field(min_length=1)
    currency: str | None = None
    funding_stage: str | None = None
    source_slide: int = Field(ge=1)
    supporting_quotation: str = Field(min_length=1)
    is_ambiguous: bool = False


class BusinessClaim(BaseModel):
    """A business claim with an exact source and in-deck evidence references."""

    claim_text: str = Field(min_length=1)
    source_slide: int = Field(ge=1)
    supporting_quotation: str = Field(min_length=1)
    evidence_available_within_deck: list[EvidenceReference] = Field(default_factory=list)
    initial_evidence_assessment: Literal[
        "supported", "partially_supported", "unsupported", "ambiguous"
    ]


class InconsistencyFinding(BaseModel):
    """Evidence-backed deterministic comparison between two deck statements."""

    finding_id: str = Field(min_length=1)
    category: Literal["revenue", "users", "funding"]
    severity: Literal["high", "medium", "low"]
    metric_name: str = Field(min_length=1)
    first_value: str = Field(min_length=1)
    first_slide: int = Field(ge=1)
    first_evidence: str = Field(min_length=1)
    conflicting_value: str = Field(min_length=1)
    conflicting_slide: int = Field(ge=1)
    conflicting_evidence: str = Field(min_length=1)
    explanation: str = Field(min_length=1)
    recommendation: str = Field(min_length=1)


class ClaimAssessment(BaseModel):
    """Deterministic assessment of a business claim and in-deck evidence."""

    claim: str = Field(min_length=1)
    source_slide: int = Field(ge=1)
    claim_evidence: str = Field(min_length=1)
    evidence_status: Literal[
        "supported", "partially_supported", "unsupported", "unverifiable"
    ]
    supporting_evidence: list[EvidenceReference] = Field(default_factory=list)
    supporting_slides: list[int] = Field(default_factory=list)
    explanation: str = Field(min_length=1)
    severity: Literal["high", "medium", "low"]


class DeckAnalysisResponse(BaseModel):
    """Structured business information extracted from supplied page text."""

    revenue_metrics: list[RevenueMetric]
    user_metrics: list[UserMetric]
    funding_ask: FundingAsk | None
    claims: list[BusinessClaim]
    extraction_warnings: list[str]
    inconsistency_findings: list[InconsistencyFinding] = Field(default_factory=list)
    claim_assessments: list[ClaimAssessment] = Field(default_factory=list)


class AnalysisSummary(BaseModel):
    """Counts distinguish Gemini-extracted claims from assessed claims."""

    revenue_metric_count: int = Field(ge=0)
    user_metric_count: int = Field(ge=0)
    claim_count: int = Field(
        ge=0,
        description="Number of extracted BusinessClaim entries in the claims array.",
    )
    claim_assessment_count: int = Field(
        ge=0,
        description="Number of entries in claim_assessments, including deterministic page-text discoveries.",
    )
    inconsistency_count: int = Field(ge=0)
    unsupported_claim_count: int = Field(
        ge=0,
        description="Number of claim_assessments whose evidence_status is unsupported.",
    )
    unverifiable_claim_count: int = Field(
        ge=0,
        description="Number of claim_assessments whose evidence_status is unverifiable.",
    )


class AnalysisReport(DeckAnalysisResponse):
    """Completed analysis with safe retrieval metadata."""

    analysis_id: str = Field(min_length=1)
    filename: str = Field(min_length=1)
    page_count: int = Field(ge=1)
    analysis_summary: AnalysisSummary
