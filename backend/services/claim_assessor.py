"""Deterministic evidence assessment for extracted business claims."""

from __future__ import annotations

import re
from dataclasses import dataclass

from backend.schemas.upload import (
    BusinessClaim,
    ClaimAssessment,
    DeckAnalysisResponse,
    EvidenceReference,
    ExtractedPage,
)

_CLAIM_LABELS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\b(?:1st|first)\s+to\s+market\b", re.IGNORECASE), "leadership"),
    (re.compile(r"\bhost\s+incentives?\b", re.IGNORECASE), "host_incentive"),
    (re.compile(r"\bease\s+of\s+use\b", re.IGNORECASE), "usability"),
    (re.compile(r"\bdesign\s*&\s*brand\b", re.IGNORECASE), "design_brand"),
)
_NUMBER_PATTERN = re.compile(r"(?:[$€£₹]\s*)?\d[\d,.]*(?:\s*[KMB])?%?", re.IGNORECASE)


@dataclass(frozen=True)
class _Candidate:
    claim: str
    source_slide: int
    claim_evidence: str
    topic: str


def _normalized(value: str) -> str:
    return " ".join(value.casefold().split())


def _topic(claim: str) -> str:
    text = claim.casefold()
    if "host incentive" in text or "host incentives" in text:
        return "host_incentive"
    if any(word in text for word in ("commission", "take rate", "business model")):
        return "business_model"
    if any(word in text for word in ("first to market", "1st to market", "market leader", "market leadership", "market share")):
        return "leadership"
    if "ease of use" in text or "easy to use" in text or "usability" in text:
        return "usability"
    if "design" in text or "brand" in text:
        return "design_brand"
    if any(word in text for word in ("customer", "user", "adoption")):
        return "customer_adoption"
    if any(word in text for word in ("revenue", "arr", "mrr", "sales", "financial performance")):
        return "revenue"
    if any(word in text for word in ("growth", "projected", "forecast", "target")):
        return "growth_projection"
    if any(word in text for word in ("competitive", "advantage", "differentiat", "unique")):
        return "competitive"
    return "general"


def _discover_candidates(
    analysis: DeckAnalysisResponse, pages: list[ExtractedPage]
) -> list[_Candidate]:
    candidates = [
        _Candidate(
            claim=item.claim_text,
            source_slide=item.source_slide,
            claim_evidence=item.supporting_quotation,
            topic=_topic(item.claim_text),
        )
        for item in analysis.claims
    ]
    for page in pages:
        normalized_text = " ".join(page.extracted_text.split())
        for pattern, topic in _CLAIM_LABELS:
            for match in pattern.finditer(normalized_text):
                candidates.append(
                    _Candidate(
                        claim=match.group(0),
                        source_slide=page.page_number,
                        claim_evidence=match.group(0),
                        topic=topic,
                    )
                )

    unique: list[_Candidate] = []
    seen: set[tuple[int, str]] = set()
    for candidate in candidates:
        identity = (candidate.source_slide, _normalized(candidate.claim))
        if identity not in seen:
            seen.add(identity)
            unique.append(candidate)
    return unique


def _topic_matches(text: str, topic: str) -> bool:
    lowered = text.casefold()
    keywords = {
        "business_model": ("commission", "take rate", "fee per transaction", "transaction fee"),
        "host_incentive": ("host incentive", "host reward", "incentive payment"),
        "leadership": ("market share", "market leader", "first to market", "1st to market", "competitor launch"),
        "usability": ("usability", "ease of use", "easy to use", "user test", "satisfaction", "nps"),
        "design_brand": ("design", "brand awareness", "brand recognition", "brand survey"),
        "customer_adoption": ("registered user", "active user", "paying customer", "customer adoption", "users", "customers"),
        "revenue": ("revenue", "arr", "mrr", "sales", "financial performance"),
        "growth_projection": ("growth", "grew", "projected", "forecast", "target"),
        "competitive": ("competitor", "competitive", "differentiation", "unique", "advantage"),
        "general": (),
    }
    return any(keyword in lowered for keyword in keywords[topic])


def _metric_evidence(analysis: DeckAnalysisResponse, candidate: _Candidate) -> list[EvidenceReference]:
    references: list[EvidenceReference] = []
    if candidate.topic in {"revenue", "growth_projection"}:
        for metric in analysis.revenue_metrics:
            if candidate.topic == "revenue" and not _topic_matches(metric.metric_type, "revenue"):
                continue
            references.append(
                EvidenceReference(
                    source_slide=metric.source_slide,
                    quotation=metric.supporting_quotation,
                )
            )
    if candidate.topic == "customer_adoption":
        for metric in analysis.user_metrics:
            if _topic_matches(metric.metric_type, "customer_adoption"):
                references.append(
                    EvidenceReference(
                        source_slide=metric.source_slide,
                        quotation=metric.supporting_quotation,
                    )
                )
    return references


def _claim_references(
    analysis: DeckAnalysisResponse, candidate: _Candidate
) -> list[EvidenceReference]:
    references: list[EvidenceReference] = []
    for source_claim in analysis.claims:
        for evidence in source_claim.evidence_available_within_deck:
            if _topic_matches(evidence.quotation, candidate.topic):
                references.append(evidence)
    return references


def _page_evidence(pages: list[ExtractedPage], candidate: _Candidate) -> list[EvidenceReference]:
    """Collect only quantified, topic-specific page lines as potential evidence."""
    patterns = {
        "leadership": re.compile(r"(?:market\s+share.*\d|\d.*market\s+share|competitor.*(?:launched|founded).*\b(?:19|20)\d{2})", re.I),
        "usability": re.compile(r"(?:user\s+test|usability|satisfaction|nps|survey).*\d|\d.*(?:user\s+test|usability|satisfaction|nps|survey)", re.I),
        "design_brand": re.compile(r"(?:brand\s+(?:awareness|recognition)|design\s+survey).*\d|\d.*(?:brand\s+(?:awareness|recognition)|design\s+survey)", re.I),
        "business_model": re.compile(r"(?:commission|take\s+rate|transaction\s+fee).*\d|\d.*(?:commission|take\s+rate|transaction\s+fee)", re.I),
        "host_incentive": re.compile(r"(?:host\s+incentive|host\s+reward|incentive\s+payment).*\d|\d.*(?:host\s+incentive|host\s+reward|incentive\s+payment)", re.I),
        "customer_adoption": re.compile(r"(?:registered\s+users?|active\s+users?|paying\s+customers?|customer\s+adoption).*\d|\d.*(?:registered\s+users?|active\s+users?|paying\s+customers?|customer\s+adoption)", re.I),
        "revenue": re.compile(r"(?:revenue|\barr\b|\bmrr\b|sales).*\d|\d.*(?:revenue|\barr\b|\bmrr\b|sales)", re.I),
        "growth_projection": re.compile(r"(?:growth|grew|projected|forecast|target).*\d|\d.*(?:growth|grew|projected|forecast|target)", re.I),
        "competitive": re.compile(r"(?:competitor|competitive|differentiation|unique|advantage).*\d|\d.*(?:competitor|competitive|differentiation|unique|advantage)", re.I),
        "general": re.compile(r"(?!)"),
    }
    pattern = patterns[candidate.topic]
    references = []
    claim_evidence = _normalized(candidate.claim_evidence)
    for page in pages:
        for line in page.extracted_text.splitlines():
            quote = line.strip()
            if not quote or not pattern.search(quote):
                continue
            if _normalized(quote) == claim_evidence:
                continue
            if any(char.isdigit() for char in quote):
                references.append(EvidenceReference(source_slide=page.page_number, quotation=quote))
    return references


def _same_claim_reference(candidate: _Candidate, evidence: EvidenceReference) -> bool:
    return _normalized(candidate.claim_evidence) == _normalized(evidence.quotation)


def _supports_claim(candidate: _Candidate, evidence: list[EvidenceReference]) -> bool:
    if not evidence:
        return False

    def values(text: str) -> set[str]:
        output: set[str] = set()
        for matched in _NUMBER_PATTERN.findall(text):
            token = matched.strip().rstrip(".,")
            if not re.fullmatch(r"(?:19|20)\d{2}", token):
                output.add(_normalized(token))
        return output

    claim_numbers = values(candidate.claim)
    evidence_numbers = {token for reference in evidence for token in values(reference.quotation)}
    if candidate.topic in {"revenue", "customer_adoption", "business_model"}:
        return bool(claim_numbers and claim_numbers.intersection(evidence_numbers))
    if candidate.topic == "growth_projection":
        return len(evidence) >= 2
    return len(evidence) >= 2


def _classification(candidate: _Candidate, evidence: list[EvidenceReference]) -> tuple[str, str, str]:
    text = candidate.claim.casefold()
    if _supports_claim(candidate, evidence):
        return (
            "supported",
            "Relevant in-deck evidence directly matches the claim's metric or stated result.",
            "low",
        )
    if evidence:
        return (
            "partially_supported",
            "Relevant in-deck evidence exists, but it does not establish every part of the claim.",
            "medium",
        )
    if any(word in text for word in ("project", "forecast", "target", "aim", "goal")):
        return (
            "unverifiable",
            "The claim is forward-looking; the deck does not provide enough assumptions or outcome data to evaluate it. It is not treated as a failed historical fact.",
            "low",
        )
    if candidate.topic in {"usability", "design_brand", "competitive"}:
        return (
            "unverifiable",
            "This subjective or comparative claim cannot be evaluated from the deck's available measurements or independent comparisons.",
            "low",
        )
    if candidate.topic == "leadership":
        return (
            "unsupported",
            "The deck states a market leadership or first-to-market claim but provides no relevant market-share or competitor-timing evidence.",
            "high",
        )
    if candidate.topic in {"business_model", "host_incentive"}:
        metric_label = "host-incentive" if candidate.topic == "host_incentive" else "business-model"
        return (
            "unsupported",
            f"The deck states a {metric_label} assertion, but no separate, relevant evidence corroborates it.",
            "medium",
        )
    return (
        "unsupported",
        "The deck states a factual claim without relevant supporting evidence elsewhere in the deck.",
        "medium",
    )


def assess_claims(
    analysis: DeckAnalysisResponse,
    pages: list[ExtractedPage],
) -> list[ClaimAssessment]:
    """Assess extracted claims and a small set of explicit competitive labels."""
    assessments: list[ClaimAssessment] = []
    seen: set[tuple[int, str]] = set()
    for candidate in _discover_candidates(analysis, pages):
        identity = (candidate.source_slide, _normalized(candidate.claim))
        if identity in seen:
            continue
        seen.add(identity)

        evidence = (
            _metric_evidence(analysis, candidate)
            + _claim_references(analysis, candidate)
            + _page_evidence(pages, candidate)
        )
        unique_evidence: list[EvidenceReference] = []
        evidence_keys: set[tuple[int, str]] = set()
        for reference in evidence:
            if _same_claim_reference(candidate, reference):
                continue
            key = (reference.source_slide, _normalized(reference.quotation))
            if key not in evidence_keys:
                evidence_keys.add(key)
                unique_evidence.append(reference)

        status, explanation, severity = _classification(candidate, unique_evidence)
        assessments.append(
            ClaimAssessment(
                claim=candidate.claim,
                source_slide=candidate.source_slide,
                claim_evidence=candidate.claim_evidence,
                evidence_status=status,  # type: ignore[arg-type]
                supporting_evidence=unique_evidence,
                supporting_slides=sorted({item.source_slide for item in unique_evidence}),
                explanation=explanation,
                severity=severity,  # type: ignore[arg-type]
            )
        )
    return assessments


def recover_explicit_business_model_claims(
    claims: list[BusinessClaim], pages: list[ExtractedPage]
) -> list[BusinessClaim]:
    """Retain explicit commission/take-rate statements omitted by the LLM.

    This is a text-grounded recovery rule, not a deck-specific claim template:
    it copies a full source line verbatim and only recognizes generic business
    model terms. The normal source-slide evidence validation still applies.
    """
    recovered = list(claims)
    existing_quotes = {
        (item.source_slide, _normalized(item.supporting_quotation)) for item in claims
    }
    for page in pages:
        for raw_line in page.extracted_text.splitlines():
            quote = raw_line.strip()
            if len(quote.split()) < 3 or not re.search(r"\b(?:commission|take\s+rate)\b", quote, re.I):
                continue
            identity = (page.page_number, _normalized(quote))
            if identity in existing_quotes:
                continue
            recovered.append(
                BusinessClaim(
                    claim_text=quote,
                    source_slide=page.page_number,
                    supporting_quotation=quote,
                    evidence_available_within_deck=[],
                    initial_evidence_assessment="ambiguous",
                )
            )
            existing_quotes.add(identity)
    return recovered
