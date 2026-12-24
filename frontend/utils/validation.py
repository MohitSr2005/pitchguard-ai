"""Structural checks for API responses before rendering them."""

from typing import Any


def validate_analysis_report(report: Any) -> dict[str, Any]:
    required_lists = (
        "revenue_metrics",
        "user_metrics",
        "claims",
        "inconsistency_findings",
        "claim_assessments",
        "extraction_warnings",
    )
    if not isinstance(report, dict):
        raise ValueError("The analysis service returned an unexpected response.")
    if not isinstance(report.get("analysis_id"), str) or not report["analysis_id"]:
        raise ValueError("The analysis response did not include a report ID.")
    if not isinstance(report.get("analysis_summary"), dict):
        raise ValueError("The analysis response did not include a valid summary.")
    for key in required_lists:
        if not isinstance(report.get(key), list):
            raise ValueError("The analysis service returned an incomplete report.")
    return report
