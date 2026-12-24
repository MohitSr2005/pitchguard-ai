"""Deterministic claim assessment tests using synthetic slide data."""

from backend.schemas.upload import (
    BusinessClaim,
    DeckAnalysisResponse,
    EvidenceReference,
    ExtractedPage,
    RevenueMetric,
)
from backend.services.claim_assessor import assess_claims


def page(number: int, text: str) -> ExtractedPage:
    return ExtractedPage(page_number=number, extracted_text=text, extraction_status="ok")


def claim(text: str, slide: int, quote: str | None = None, evidence=None) -> BusinessClaim:
    return BusinessClaim(
        claim_text=text,
        source_slide=slide,
        supporting_quotation=quote or text,
        evidence_available_within_deck=evidence or [],
        initial_evidence_assessment="ambiguous",
    )


def analysis(claims=None, revenue=None, users=None) -> DeckAnalysisResponse:
    return DeckAnalysisResponse(
        revenue_metrics=revenue or [],
        user_metrics=users or [],
        funding_ask=None,
        claims=claims or [],
        extraction_warnings=[],
    )


def test_supported_revenue_claim_uses_relevant_evidence_from_another_slide() -> None:
    quote = "Annual revenue reached $2M in 2024."
    metric = RevenueMetric(
        amount="$2M", currency="USD", reporting_period="2024", metric_type="annual revenue",
        value_status="actual", source_slide=2, supporting_quotation=quote,
    )
    result = assess_claims(
        analysis(claims=[claim("We generated $2M in revenue in 2024.", 1)], revenue=[metric]),
        [page(1, "We generated $2M in revenue in 2024."), page(2, quote)],
    )

    assert len(result) == 1
    assert result[0].evidence_status == "supported"
    assert result[0].supporting_slides == [2]
    assert result[0].supporting_evidence[0].quotation == quote


def test_market_leadership_without_evidence_is_unsupported() -> None:
    text = "We are the market leader."
    result = assess_claims(analysis(claims=[claim(text, 1)]), [page(1, text)])

    assert result[0].evidence_status == "unsupported"
    assert result[0].supporting_evidence == []
    assert result[0].severity == "high"


def test_growth_claim_with_relevant_but_insufficient_metric_is_partial() -> None:
    claim_text = "Revenue growth reached 30% in 2024."
    metric_quote = "Annual revenue was $2M in 2024."
    metric = RevenueMetric(
        amount="$2M", currency="USD", reporting_period="2024", metric_type="annual revenue",
        value_status="actual", source_slide=2, supporting_quotation=metric_quote,
    )
    result = assess_claims(
        analysis(claims=[claim(claim_text, 1)], revenue=[metric]),
        [page(1, claim_text), page(2, metric_quote)],
    )

    assert result[0].evidence_status == "partially_supported"
    assert result[0].supporting_slides == [2]


def test_unverifiable_competitive_claim_is_not_marked_unsupported() -> None:
    claim_text = "Our product is uniquely easy to use."
    result = assess_claims(analysis(claims=[claim(claim_text, 1)]), [page(1, claim_text)])

    assert result[0].evidence_status == "unverifiable"
    assert result[0].severity == "low"


def test_forward_looking_projection_is_unverifiable_without_outcome_evidence() -> None:
    claim_text = "We project revenue will reach $5M in 2027."
    result = assess_claims(analysis(claims=[claim(claim_text, 1)]), [page(1, claim_text)])

    assert result[0].evidence_status == "unverifiable"
    assert "forward-looking" in result[0].explanation


def test_irrelevant_numbers_do_not_support_market_leadership() -> None:
    claim_text = "We are first to market."
    irrelevant = EvidenceReference(source_slide=2, quotation="We have 52M registered users.")
    result = assess_claims(
        analysis(claims=[claim(claim_text, 1, evidence=[irrelevant])]),
        [page(1, claim_text), page(2, irrelevant.quotation)],
    )

    assert result[0].evidence_status == "unsupported"
    assert result[0].supporting_evidence == []


def test_missing_evidence_is_not_fabricated() -> None:
    claim_text = "Our patented platform is unique."
    result = assess_claims(analysis(claims=[claim(claim_text, 3)]), [page(3, claim_text)])

    assert result[0].supporting_evidence == []
    assert result[0].supporting_slides == []
    assert result[0].evidence_status == "unverifiable"


def test_duplicate_claims_are_assessed_once() -> None:
    repeated = claim("We are the market leader.", 1)
    result = assess_claims(
        analysis(claims=[repeated, repeated.model_copy(deep=True)]),
        [page(1, repeated.supporting_quotation)],
    )

    assert len(result) == 1


def test_airbnb_commission_statement_is_not_supported_by_its_own_quote() -> None:
    quote = "We take a 10% commission on each transaction."
    self_reference = EvidenceReference(source_slide=7, quotation=quote)
    result = assess_claims(
        analysis(claims=[claim(quote, 7, evidence=[self_reference])]),
        [page(7, quote)],
    )

    assert result[0].evidence_status == "unsupported"
    assert result[0].supporting_evidence == []


def test_airbnb_slide_ten_claim_labels_are_assessed_from_exact_page_text() -> None:
    slide_text = (
        "Competitive Advantages\n1st\nTO\nMARKET\nHOST\nINCENTIVE\n"
        "Lorem ipsum placeholder.\nEASE\nOF\nUSE\nDESIGN\n&\nBRAND"
    )
    result = assess_claims(analysis(), [page(10, slide_text)])
    by_claim = {assessment.claim.casefold(): assessment for assessment in result}

    assert by_claim["1st to market"].evidence_status == "unsupported"
    assert by_claim["host incentive"].evidence_status == "unsupported"
    assert by_claim["ease of use"].evidence_status == "unverifiable"
    assert by_claim["design & brand"].evidence_status == "unverifiable"
    assert all(assessment.source_slide == 10 for assessment in result)
