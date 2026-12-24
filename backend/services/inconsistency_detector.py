"""Deterministic, evidence-backed comparison of extracted deck metrics."""

from __future__ import annotations

import hashlib
import re
from decimal import Decimal, InvalidOperation
from itertools import combinations

from backend.schemas.upload import (
    BusinessClaim,
    DeckAnalysisResponse,
    FundingAsk,
    InconsistencyFinding,
    RevenueMetric,
    UserMetric,
)

_AMOUNT_PATTERN = re.compile(
    r"^\s*(?:[$€£₹]\s*)?(-?\d[\d,]*(?:\.\d+)?)\s*"
    r"(k|m|b|thousand|million|billion)?\s*$",
    re.IGNORECASE,
)
_GROWTH_PATTERN = re.compile(r"(?<!\d)(\d+(?:\.\d+)?)\s*%")
_YEAR_PATTERN = re.compile(r"\b(?:19|20)\d{2}\b")


def _normalized(value: str) -> str:
    return " ".join(value.casefold().split())


def _number(value: str) -> Decimal | None:
    """Parse plain amounts and K/M/B suffixes without rounding values."""
    match = _AMOUNT_PATTERN.fullmatch(value)
    if not match:
        return None
    try:
        amount = Decimal(match.group(1).replace(",", ""))
    except InvalidOperation:
        return None
    suffix = (match.group(2) or "").casefold()
    scale = {
        "k": Decimal(1_000),
        "thousand": Decimal(1_000),
        "m": Decimal(1_000_000),
        "million": Decimal(1_000_000),
        "b": Decimal(1_000_000_000),
        "billion": Decimal(1_000_000_000),
    }.get(suffix, Decimal(1))
    return amount * scale


def _currency(currency: str | None, amount: str) -> str | None:
    raw = (currency or "").strip().casefold()
    if not raw:
        raw = next((symbol for symbol in ("$", "€", "£", "₹") if symbol in amount), "")
    aliases = {
        "$": "USD",
        "us$": "USD",
        "usd": "USD",
        "us dollars": "USD",
        "€": "EUR",
        "eur": "EUR",
        "£": "GBP",
        "gbp": "GBP",
        "₹": "INR",
        "inr": "INR",
    }
    return aliases.get(raw, raw.upper() if raw else None)


def _period(value: str | None) -> str | None:
    if not value or not value.strip():
        return None
    normalized = _normalized(value)
    normalized = re.sub(r"\bfy\s*(\d{4})\b", r"\1", normalized)
    normalized = re.sub(r"\bfiscal year\s*(\d{4})\b", r"\1", normalized)
    return normalized


def _revenue_kind(metric_type: str) -> str:
    normalized = _normalized(metric_type)
    aliases = {
        "annual recurring revenue": "arr",
        "arr": "arr",
        "monthly recurring revenue": "mrr",
        "mrr": "mrr",
        "annual revenue": "annual revenue",
        "yearly revenue": "annual revenue",
        "monthly revenue": "monthly revenue",
        "revenue": "revenue",
    }
    return aliases.get(normalized, normalized)


def _user_kind(metric_type: str) -> str | None:
    normalized = _normalized(metric_type)
    if any(term in normalized for term in ("trip", "booking", "visitor", "listing", "traffic", "market size")):
        return None
    if "registered" in normalized:
        return "registered users"
    if "active" in normalized:
        return "active users"
    if "paying" in normalized or "paid customer" in normalized:
        return "paying customers"
    if "customer" in normalized:
        return "customers"
    if "user" in normalized:
        return "users"
    return None


def _finding_id(category: str, signature: str) -> str:
    digest = hashlib.sha256(signature.encode("utf-8")).hexdigest()[:12]
    return f"{category.upper()}-{digest}"


def _finding(
    *,
    category: str,
    severity: str,
    metric_name: str,
    first_value: str,
    first_slide: int,
    first_evidence: str,
    conflicting_value: str,
    conflicting_slide: int,
    conflicting_evidence: str,
    explanation: str,
    recommendation: str,
) -> InconsistencyFinding:
    signature = "|".join(
        (
            category,
            _normalized(metric_name),
            _normalized(first_value),
            _normalized(conflicting_value),
            _normalized(explanation),
        )
    )
    return InconsistencyFinding(
        finding_id=_finding_id(category, signature),
        category=category,  # type: ignore[arg-type]
        severity=severity,  # type: ignore[arg-type]
        metric_name=metric_name,
        first_value=first_value,
        first_slide=first_slide,
        first_evidence=first_evidence,
        conflicting_value=conflicting_value,
        conflicting_slide=conflicting_slide,
        conflicting_evidence=conflicting_evidence,
        explanation=explanation,
        recommendation=recommendation,
    )


def _revenue_findings(metrics: list[RevenueMetric]) -> list[InconsistencyFinding]:
    findings: list[InconsistencyFinding] = []
    for left, right in combinations(metrics, 2):
        left_kind = _revenue_kind(left.metric_type)
        right_kind = _revenue_kind(right.metric_type)
        arr_mrr_pair = {left_kind, right_kind} == {"arr", "mrr"}
        if left_kind != right_kind and not arr_mrr_pair:
            continue
        if _period(left.reporting_period) is None or _period(left.reporting_period) != _period(right.reporting_period):
            continue
        if left.value_status != right.value_status or left.value_status == "ambiguous":
            # Actual, projected, targeted, and ambiguous amounts are distinct categories.
            continue

        left_currency = _currency(left.currency, left.amount)
        right_currency = _currency(right.currency, right.amount)
        if (left_currency is None) != (right_currency is None):
            continue
        left_amount = _number(left.amount)
        right_amount = _number(right.amount)
        if left_currency != right_currency:
            reason = f"The same metric and period are labeled with different currencies ({left_currency} vs {right_currency})."
        elif arr_mrr_pair and left_amount is not None and right_amount is not None:
            arr_amount = left_amount if left_kind == "arr" else right_amount
            mrr_amount = right_amount if left_kind == "arr" else left_amount
            if arr_amount == mrr_amount * 12:
                continue
            reason = "ARR does not equal twelve times MRR for the same period, currency, and actual/projected category."
        elif left_amount is not None and right_amount is not None and left_amount != right_amount:
            reason = f"The same {left.value_status} metric is reported with different normalized amounts for the same period."
        else:
            continue
        findings.append(
            _finding(
                category="revenue",
                severity="medium" if arr_mrr_pair else "high",
                metric_name=f"{left.metric_type} ({left.reporting_period}, {left.value_status})",
                first_value=left.amount,
                first_slide=left.source_slide,
                first_evidence=left.supporting_quotation,
                conflicting_value=right.amount,
                conflicting_slide=right.source_slide,
                conflicting_evidence=right.supporting_quotation,
                explanation=reason,
                recommendation="Confirm the metric definition, reporting period, and currency, then use the reconciled figure consistently.",
            )
        )
    return findings


def _user_findings(metrics: list[UserMetric]) -> list[InconsistencyFinding]:
    findings: list[InconsistencyFinding] = []
    for left, right in combinations(metrics, 2):
        metric_kind = _user_kind(left.metric_type)
        if metric_kind is None or metric_kind != _user_kind(right.metric_type):
            continue
        left_count = _number(left.count)
        right_count = _number(right.count)
        if left_count is None or right_count is None or left_count == right_count:
            continue
        findings.append(
            _finding(
                category="users",
                severity="medium",
                metric_name=metric_kind,
                first_value=left.count,
                first_slide=left.source_slide,
                first_evidence=left.supporting_quotation,
                conflicting_value=right.count,
                conflicting_slide=right.source_slide,
                conflicting_evidence=right.supporting_quotation,
                explanation="Different counts are stated for the same user/customer metric; the extracted schema does not include a reporting date to explain the change.",
                recommendation="Confirm whether the figures refer to different dates or definitions, and label the reporting date and metric consistently.",
            )
        )
    return findings


def _funding_findings(asks: list[FundingAsk]) -> list[InconsistencyFinding]:
    findings: list[InconsistencyFinding] = []
    for left, right in combinations(asks, 2):
        left_amount = _number(left.amount)
        right_amount = _number(right.amount)
        left_currency = _currency(left.currency, left.amount)
        right_currency = _currency(right.currency, right.amount)
        amount_conflict = left_amount is not None and right_amount is not None and left_amount != right_amount
        currency_conflict = left_currency is not None and right_currency is not None and left_currency != right_currency
        stage_conflict = bool(
            left.funding_stage
            and right.funding_stage
            and _normalized(left.funding_stage) != _normalized(right.funding_stage)
        )
        if not (amount_conflict or currency_conflict or stage_conflict):
            continue
        reasons = []
        if amount_conflict:
            reasons.append("the requested amounts differ")
        if currency_conflict:
            reasons.append("the stated currencies differ")
        if stage_conflict:
            reasons.append("the explicitly stated funding stages differ")
        findings.append(
            _finding(
                category="funding",
                severity="high" if amount_conflict or currency_conflict else "medium",
                metric_name="funding ask",
                first_value=f"{left.amount} {left.currency or ''}".strip(),
                first_slide=left.source_slide,
                first_evidence=left.supporting_quotation,
                conflicting_value=f"{right.amount} {right.currency or ''}".strip(),
                conflicting_slide=right.source_slide,
                conflicting_evidence=right.supporting_quotation,
                explanation="Conflicting funding asks were explicitly stated: " + "; ".join(reasons) + ".",
                recommendation="Confirm the intended raise amount, currency, and stage, then use one consistent ask.",
            )
        )
    return findings


def _growth_claim_findings(analysis: DeckAnalysisResponse) -> list[InconsistencyFinding]:
    """Compare growth percentages only when metric, explicit year, and status match."""
    observations: list[tuple[str, str, str, str, str, BusinessClaim]] = []
    for claim in analysis.claims:
        if _normalized(claim.supporting_quotation) in _normalized(claim.claim_text):
            text = claim.claim_text
        elif _normalized(claim.claim_text) in _normalized(claim.supporting_quotation):
            text = claim.supporting_quotation
        else:
            text = f"{claim.claim_text} {claim.supporting_quotation}"
        lowered = text.casefold()
        if not any(word in lowered for word in ("growth", "grew", "increased", "increase", "declined", "decreased")):
            continue
        years = _YEAR_PATTERN.findall(text)
        rates = _GROWTH_PATTERN.findall(text)
        if len(years) != 1 or len(rates) != 1:
            continue
        metric = next(
            (name for name in ("arr", "mrr", "revenue", "registered users", "active users", "user growth", "customer growth", "users", "customers") if name in lowered),
            None,
        )
        if metric is None:
            continue
        status = next((name for name in ("projected", "targeted", "actual") if name in lowered), "unspecified")
        category = "users" if "user" in metric or "customer" in metric else "revenue"
        observations.append((category, metric, years[0], status, rates[0], claim))

    findings: list[InconsistencyFinding] = []
    for left, right in combinations(observations, 2):
        if left[:4] != right[:4] or Decimal(left[4]) == Decimal(right[4]):
            continue
        findings.append(
            _finding(
                category=left[0],
                severity="medium",
                metric_name=f"{left[1]} growth ({left[2]})",
                first_value=f"{left[4]}%",
                first_slide=left[5].source_slide,
                first_evidence=left[5].supporting_quotation,
                conflicting_value=f"{right[4]}%",
                conflicting_slide=right[5].source_slide,
                conflicting_evidence=right[5].supporting_quotation,
                explanation="Different growth percentages are stated for the same metric, year, and actual/projected category.",
                recommendation="Confirm the calculation and reporting basis, then reconcile both growth statements.",
            )
        )
    return findings


def detect_inconsistencies(
    analysis: DeckAnalysisResponse,
    funding_asks: list[FundingAsk] | None = None,
) -> list[InconsistencyFinding]:
    """Return only deterministic conflicts supported by both source quotations."""
    asks = funding_asks if funding_asks is not None else ([analysis.funding_ask] if analysis.funding_ask else [])
    findings = (
        _revenue_findings(analysis.revenue_metrics)
        + _user_findings(analysis.user_metrics)
        + _funding_findings(asks)
        + _growth_claim_findings(analysis)
    )
    unique: list[InconsistencyFinding] = []
    seen: set[str] = set()
    for finding in findings:
        if finding.finding_id not in seen:
            seen.add(finding.finding_id)
            unique.append(finding)
    return unique
