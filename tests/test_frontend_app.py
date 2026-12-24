"""Streamlit AppTest checks for navigation and genuine sample report rendering."""

import json
from pathlib import Path

from streamlit.testing.v1 import AppTest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
APP_PATH = PROJECT_ROOT / "frontend" / "app.py"


def _sample_report() -> dict:
    report = json.loads((PROJECT_ROOT / "outputs" / "sample_analysis.json").read_text(encoding="utf-8"))
    report.update(
        analysis_id="streamlit-apptest-report",
        filename="airbnb_pitch_deck.pdf",
        page_count=11,
    )
    assessments = report["claim_assessments"]
    report["analysis_summary"] = {
        "revenue_metric_count": len(report["revenue_metrics"]),
        "user_metric_count": len(report["user_metrics"]),
        "claim_count": len(report["claims"]),
        "claim_assessment_count": len(assessments),
        "inconsistency_count": len(report["inconsistency_findings"]),
        "unsupported_claim_count": sum(
            assessment["evidence_status"] == "unsupported" for assessment in assessments
        ),
        "unverifiable_claim_count": sum(
            assessment["evidence_status"] == "unverifiable" for assessment in assessments
        ),
    }
    return report


def test_streamlit_navigation_covers_all_main_pages(monkeypatch) -> None:
    monkeypatch.setattr("frontend.utils.api.get_health", lambda _url: {"status": "ok"})
    app = AppTest.from_file(APP_PATH).run(timeout=20)
    assert not app.exception
    assert len(app.get("file_uploader")) == 1

    for page_name, expected_text in (
        ("New Analysis", "Bring a deck into focus"),
        ("Analysis Results", "No analysis to show yet"),
        ("About", "Evidence first. Clarity next."),
        ("Dashboard", "Startup Intelligence"),
    ):
        app.radio[0].set_value(page_name).run(timeout=20)
        assert not app.exception
        assert any(expected_text in element.value for element in app.markdown)


def test_streamlit_renders_genuine_sample_claims_metrics_and_download(monkeypatch) -> None:
    monkeypatch.setattr("frontend.utils.api.get_health", lambda _url: {"status": "ok"})
    app = AppTest.from_file(APP_PATH)
    app.session_state["analysis_report"] = _sample_report()
    app.session_state["current_page"] = "Analysis Results"
    app.session_state["sidebar_page"] = "Analysis Results"
    app.run(timeout=20)

    assert not app.exception
    assert len(app.get("download_button")) == 1
    assert any("We take a 10% commission" in element.value for element in app.markdown)
    assert any("$200M" in element.value for element in app.markdown)
    assert any("Claim Intelligence" in element.value for element in app.markdown)
