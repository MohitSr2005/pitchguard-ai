"""PitchGuard AI Streamlit dashboard."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any
from html import escape

import streamlit as st
from dotenv import load_dotenv

from frontend.components.claims import render_claim_intelligence
from frontend.components.dashboard import render_welcome
from frontend.components.findings import render_consistency_findings
from frontend.components.metrics import render_financial_metrics, render_summary
from frontend.components.sidebar import render_sidebar
from frontend.utils.api import APIError, analyze_pdf, get_health
from frontend.utils.formatting import format_bytes, safe_download_name, serialize_report
from frontend.utils.validation import validate_analysis_report

MAX_UPLOAD_BYTES = 20 * 1024 * 1024
APP_DIR = Path(__file__).resolve().parent

st.set_page_config(
    page_title="PitchGuard AI | Startup Intelligence",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)


def _load_styles() -> None:
    css = (APP_DIR / "styles" / "custom.css").read_text(encoding="utf-8")
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)


def _render_connection_status(base_url: str) -> None:
    try:
        health = get_health(base_url)
        is_ready = health.get("status") == "ok"
        label = "Backend connected" if is_ready else "Backend needs configuration"
        tone = "connected" if is_ready else "degraded"
    except APIError:
        label, tone = "Backend unavailable", "offline"
    st.markdown(
        f'<div class="connection-status {tone}"><span class="connection-dot"></span>{label}</div>',
        unsafe_allow_html=True,
    )


def _show_upload(base_url: str) -> None:
    st.markdown('<div class="section-kicker">NEW ANALYSIS</div>', unsafe_allow_html=True)
    st.markdown('<h2 class="section-title">Bring a deck into focus</h2>', unsafe_allow_html=True)
    st.markdown(
        '<p class="section-copy">Upload a PDF and get a structured, evidence-linked read on the story behind the numbers.</p>',
        unsafe_allow_html=True,
    )

    with st.container(border=True):
        st.markdown('<div class="upload-heading"><span class="upload-heading-icon">↑</span> Pitch deck PDF</div>', unsafe_allow_html=True)
        st.markdown(
            '<div class="upload-caption">Your deck is processed page by page. Evidence and source slides stay attached to each finding.</div>',
            unsafe_allow_html=True,
        )
        uploaded = st.file_uploader(
            "Choose a PDF deck",
            type=["pdf"],
            accept_multiple_files=False,
            help="PDF only · Maximum file size 20 MB",
            label_visibility="collapsed",
        )
        if uploaded is not None:
            file_size = uploaded.size
            left, right = st.columns([3, 1])
            with left:
                st.markdown(f"**{uploaded.name}**")
            with right:
                st.markdown(f'<span class="file-size">{format_bytes(file_size)}</span>', unsafe_allow_html=True)

            if file_size > MAX_UPLOAD_BYTES:
                st.error("This file is larger than 20 MB. Choose a smaller PDF to continue.")
                return

            if st.button(
                "Analyze pitch deck",
                type="primary",
                icon=":material/arrow_forward:",
                use_container_width=True,
                disabled=st.session_state.get("analysis_running", False),
            ):
                st.session_state.analysis_running = True
                progress = st.status("Analysis in progress", expanded=True)
                progress.write("Uploading document and extracting page text")
                progress.write("Analyzing financial and customer metrics")
                progress.write("Assessing claims and checking consistency")
                progress.write("Validating evidence and preparing the report")
                try:
                    report = validate_analysis_report(
                        analyze_pdf(base_url, uploaded.name, uploaded.getvalue())
                    )
                    st.session_state.analysis_report = report
                    st.session_state.current_page = "Analysis Results"
                    st.session_state._sync_sidebar_page = True
                    progress.update(label="Analysis complete", state="complete", expanded=False)
                    st.rerun()
                except APIError as exc:
                    progress.update(label="Analysis could not be completed", state="error", expanded=True)
                    st.error(str(exc))
                except ValueError as exc:
                    progress.update(label="Unexpected analysis response", state="error", expanded=True)
                    st.error(str(exc))
                finally:
                    st.session_state.analysis_running = False
        else:
            st.caption("PDF format · Up to 20 MB · Scanned pages may have limited selectable text")


def _render_report(report: dict[str, Any]) -> None:
    heading_left, heading_right = st.columns([3, 1])
    with heading_left:
        st.markdown('<div class="section-kicker">ANALYSIS REPORT</div>', unsafe_allow_html=True)
        st.markdown(
            f'<div class="report-title">{escape(str(report.get("filename") or "Pitch deck analysis"))}</div>',
            unsafe_allow_html=True,
        )
        st.markdown(
            f'<div class="report-meta">{report.get("page_count", "—")} pages <span>·</span> ID <code>{report["analysis_id"]}</code></div>',
            unsafe_allow_html=True,
        )
    with heading_right:
        report_json = serialize_report(report)
        st.download_button(
            "Download JSON",
            data=report_json,
            file_name=safe_download_name(str(report.get("filename") or "pitchguard-report")),
            mime="application/json",
            use_container_width=True,
            icon=":material/download:",
        )

    st.markdown('<div class="complete-banner"><span class="complete-mark">✓</span><span><strong>Analysis complete</strong><small>All returned findings passed backend schema and evidence checks.</small></span></div>', unsafe_allow_html=True)
    render_summary(report)
    render_financial_metrics(report)
    render_consistency_findings(report.get("inconsistency_findings", []))
    render_claim_intelligence(report)

    warnings = report.get("extraction_warnings", [])
    if warnings:
        with st.expander(f"Extraction notes · {len(warnings)}", expanded=False):
            for warning in warnings:
                st.markdown(f"- {warning}")


def main() -> None:
    _load_styles()
    load_dotenv(APP_DIR.parent / ".env", override=False)
    backend_url = os.getenv("BACKEND_URL", "http://127.0.0.1:8000").rstrip("/")
    _render_connection_status(backend_url)
    if st.session_state.pop("_sync_sidebar_page", False):
        st.session_state["sidebar_page"] = st.session_state.get("current_page", "Dashboard")
    page = render_sidebar(st.session_state.get("current_page", "Dashboard"))
    st.session_state.current_page = page

    if page == "Dashboard":
        render_welcome()
        _show_upload(backend_url)
    elif page == "New Analysis":
        st.markdown('<div class="page-spacer"></div>', unsafe_allow_html=True)
        _show_upload(backend_url)
    elif page == "Analysis Results":
        report = st.session_state.get("analysis_report")
        if report:
            _render_report(report)
        else:
            st.markdown('<div class="section-kicker">YOUR WORKSPACE</div>', unsafe_allow_html=True)
            st.markdown("## No analysis to show yet")
            st.markdown("Run a deck through PitchGuard to see its metrics, evidence, and assessments here.")
            if st.button("Start a new analysis", type="primary"):
                st.session_state.current_page = "New Analysis"
                st.session_state._sync_sidebar_page = True
                st.rerun()
    else:
        st.markdown('<div class="section-kicker">ABOUT PITCHGUARD</div>', unsafe_allow_html=True)
        st.markdown("## Evidence first. Clarity next.")
        st.markdown(
            "PitchGuard AI turns pitch deck text into structured financial metrics, customer signals, consistency findings, and claim assessments. Every evidence reference is tied to a source slide."
        )
        st.caption("Analysis is based on information in the submitted deck and is not independent verification.")


main()
