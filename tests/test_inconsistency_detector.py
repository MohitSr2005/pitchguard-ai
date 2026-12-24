"""Synthetic, deterministic tests for deck inconsistency detection."""

from backend.schemas.upload import (
    BusinessClaim,
    DeckAnalysisResponse,
    FundingAsk,
    RevenueMetric,
    UserMetric,
)
from backend.services.inconsistency_detector import detect_inconsistencies


def analysis(
    revenue: list[RevenueMetric] | None = None,
    users: list[UserMetric] | None = None,
    funding: FundingAsk | None = None,
    claims: list[BusinessClaim] | None = None,
) -> DeckAnalysisResponse:
    return DeckAnalysisResponse(
        revenue_metrics=revenue or [],
        user_metrics=users or [],
        funding_ask=funding,
        claims=claims or [],
        extraction_warnings=[],
    )


def revenue(
    amount: str,
    slide: int,
    *,
    period: str | None = "2024",
    kind: str = "annual revenue",
    currency: str | None = "USD",
    status: str = "actual",
) -> RevenueMetric:
    return RevenueMetric(
        amount=amount,
        currency=currency,
        reporting_period=period,
        metric_type=kind,
        value_status=status,
        source_slide=slide,
        supporting_quotation=f"Slide {slide} says {amount} {kind} for {period or 'an unspecified period'}.",
    )


def user(count: str, slide: int, kind: str = "registered users") -> UserMetric:
    return UserMetric(
        count=count,
        metric_type=kind,
        source_slide=slide,
        supporting_quotation=f"Slide {slide} reports {count} {kind}.",
    )


def funding(amount: str, slide: int, currency: str = "USD", stage: str | None = "Seed") -> FundingAsk:
    return FundingAsk(
        amount=amount,
        currency=currency,
        funding_stage=stage,
        source_slide=slide,
        supporting_quotation=f"We are raising {amount} {currency} at {stage or 'an unstated stage'}.",
    )


def test_conflicting_revenue_for_same_period_is_reported_with_evidence() -> None:
    result = detect_inconsistencies(analysis(revenue=[revenue("$1M", 2), revenue("$1.2M", 5)]))

    assert len(result) == 1
    assert result[0].category == "revenue"
    assert result[0].first_slide == 2
    assert result[0].conflicting_slide == 5
    assert result[0].first_evidence and result[0].conflicting_evidence


def test_matching_normalized_revenue_values_do_not_conflict() -> None:
    result = detect_inconsistencies(analysis(revenue=[revenue("$1M", 2), revenue("1000K", 5)]))

    assert result == []


def test_different_reporting_periods_are_not_conflicts() -> None:
    result = detect_inconsistencies(
        analysis(revenue=[revenue("$1M", 2, period="2023"), revenue("$1.2M", 5, period="2024")])
    )

    assert result == []


def test_consistent_arr_and_mrr_are_not_reported_as_conflicts() -> None:
    result = detect_inconsistencies(
        analysis(revenue=[revenue("$1.2M", 2, kind="ARR"), revenue("$100K", 5, kind="MRR")])
    )

    assert result == []


def test_inconsistent_arr_and_mrr_relation_is_reported() -> None:
    result = detect_inconsistencies(
        analysis(revenue=[revenue("$1M", 2, kind="ARR"), revenue("$100K", 5, kind="MRR")])
    )

    assert len(result) == 1
    assert "twelve times MRR" in result[0].explanation


def test_actual_and_projected_revenue_are_not_reported_as_conflicts() -> None:
    result = detect_inconsistencies(
        analysis(revenue=[revenue("$100M", 2, status="actual"), revenue("$200M", 5, status="projected")])
    )

    assert result == []


def test_annual_and_monthly_revenue_are_not_automatically_compared() -> None:
    result = detect_inconsistencies(
        analysis(revenue=[revenue("$1M", 2, kind="annual revenue"), revenue("$100K", 5, kind="monthly revenue")])
    )

    assert result == []


def test_conflicting_registered_user_counts_are_reported() -> None:
    result = detect_inconsistencies(analysis(users=[user("100,000", 2), user("120,000", 5)]))

    assert len(result) == 1
    assert result[0].category == "users"
    assert result[0].first_value == "100,000"


def test_registered_users_are_not_compared_to_active_users() -> None:
    result = detect_inconsistencies(
        analysis(users=[user("100,000", 2, "registered users"), user("20,000", 5, "monthly active users")])
    )

    assert result == []


def test_trip_counts_are_not_treated_as_users() -> None:
    result = detect_inconsistencies(
        analysis(users=[user("10.6M", 7, "trips"), user("9M", 8, "trips")])
    )

    assert result == []


def test_conflicting_funding_asks_are_reported() -> None:
    asks = [funding("$2M", 4), funding("$3M", 9, stage="Series A")]

    result = detect_inconsistencies(analysis(), funding_asks=asks)

    assert len(result) == 1
    assert result[0].category == "funding"
    assert result[0].first_slide == 4
    assert result[0].conflicting_slide == 9


def test_funding_currency_conflict_is_reported() -> None:
    result = detect_inconsistencies(
        analysis(),
        funding_asks=[funding("$2M", 4, currency="USD"), funding("$2M", 9, currency="EUR")],
    )

    assert len(result) == 1
    assert result[0].category == "funding"
    assert "currencies differ" in result[0].explanation


def test_currency_conflict_for_comparable_revenue_is_reported() -> None:
    result = detect_inconsistencies(
        analysis(revenue=[revenue("$1M", 2, currency="USD"), revenue("€1M", 5, currency="EUR")])
    )

    assert len(result) == 1
    assert "currencies" in result[0].explanation


def test_missing_metrics_do_not_generate_findings() -> None:
    assert detect_inconsistencies(analysis()) == []


def test_duplicate_conflict_pairs_produce_one_finding() -> None:
    metrics = [revenue("$1M", 2), revenue("$2M", 5), revenue("$2M", 7)]

    result = detect_inconsistencies(analysis(revenue=metrics))

    assert len(result) == 1
    assert result[0].first_slide == 2
    assert result[0].conflicting_slide == 5


def test_revenue_growth_statements_conflict_only_for_same_metric_year_and_status() -> None:
    claims = [
        BusinessClaim(
            claim_text="Revenue grew 20% in 2024.",
            source_slide=2,
            supporting_quotation="Revenue grew 20% in 2024.",
            initial_evidence_assessment="supported",
        ),
        BusinessClaim(
            claim_text="Revenue grew 35% in 2024.",
            source_slide=5,
            supporting_quotation="Revenue grew 35% in 2024.",
            initial_evidence_assessment="supported",
        ),
    ]

    result = detect_inconsistencies(analysis(claims=claims))

    assert len(result) == 1
    assert result[0].metric_name == "revenue growth (2024)"


def test_customer_growth_claim_conflicts_are_reported_for_same_year() -> None:
    claims = [
        BusinessClaim(
            claim_text="Customers grew 20% in 2024.", source_slide=2,
            supporting_quotation="Customers grew 20% in 2024.",
            initial_evidence_assessment="supported",
        ),
        BusinessClaim(
            claim_text="Customers grew 35% in 2024.", source_slide=5,
            supporting_quotation="Customers grew 35% in 2024.",
            initial_evidence_assessment="supported",
        ),
    ]

    result = detect_inconsistencies(analysis(claims=claims))

    assert len(result) == 1
    assert result[0].category == "users"
