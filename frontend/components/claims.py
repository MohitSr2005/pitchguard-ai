"""Extracted claims and deterministic assessment presentation."""

from __future__ import annotations

from html import escape
from typing import Any

import streamlit as st


_STATUS_LABELS = {
    "supported": "Supported",
    "partially_supported": "Partially supported",
    "unsupported": "Unsupported",
    "unverifiable": "Unverifiable",
}


def _render_assessment(item: dict[str, Any], number: int) -> None:
    status = str(item.get("evidence_status", "unverifiable")).casefold()
    label = _STATUS_LABELS.get(status, status.replace("_", " ").title())
    severity = str(item.get("severity", "low")).casefold()
    slide = item.get("source_slide", "—")
    with st.container(border=True):
        top = st.columns([5, 1])
        with top[0]:
            st.markdown(
                f'<div class="claim-statement">{escape(str(item.get("claim", f"Claim {number}")))}</div>',
                unsafe_allow_html=True,
            )
        with top[1]:
            st.markdown(f'<span class="status status-{escape(status)}">{escape(label)}</span>', unsafe_allow_html=True)
        st.markdown(f'<div class="claim-meta">Slide {escape(str(slide))} <span>·</span> {escape(severity.title())} severity</div>', unsafe_allow_html=True)
        st.markdown(f"{item.get('explanation', '')}")
        st.markdown(f'<div class="quote-block"><span>CLAIM EVIDENCE · SLIDE {escape(str(slide))}</span><br/>“{escape(str(item.get("claim_evidence", "")))}”</div>', unsafe_allow_html=True)
        evidence = item.get("supporting_evidence", [])
        if evidence:
            st.markdown("**Supporting evidence**")
            for reference in evidence:
                st.markdown(
                    f'- **Slide {escape(str(reference.get("source_slide", "—")))}:** “{escape(str(reference.get("quotation", "")))}”'
                )
        elif status in {"unsupported", "partially_supported"}:
            st.caption("No supporting quotation was returned for this assessment.")
        supporting_slides = item.get("supporting_slides", [])
        if supporting_slides:
            st.caption("Supporting slides: " + ", ".join(str(slide_no) for slide_no in supporting_slides))


def render_claim_intelligence(report: dict[str, Any]) -> None:
    claims = report.get("claims", [])
    assessments = report.get("claim_assessments", [])
    st.markdown('<div class="section-heading report-section"><div><div class="section-kicker">EVIDENCE REVIEW</div><h2>Claim Intelligence</h2></div></div>', unsafe_allow_html=True)
    st.markdown(
        f'<div class="claim-count-line"><span><strong>{len(claims)}</strong> extracted claims</span><span class="count-divider"></span><span><strong>{len(assessments)}</strong> claim assessments</span></div>',
        unsafe_allow_html=True,
    )

    if assessments:
        for number, assessment in enumerate(assessments, start=1):
            _render_assessment(assessment, number)
    else:
        st.markdown('<div class="empty-state"><div class="empty-state-mark muted">—</div><div><strong>No claim assessments returned.</strong><small>The deck may not contain assessable business claims.</small></div></div>', unsafe_allow_html=True)

    if claims:
        with st.expander(f"Extracted claim records · {len(claims)}", expanded=False):
            for claim in claims:
                st.markdown(f"**Slide {claim.get('source_slide', '—')} · {claim.get('claim_text', '')}**")
                st.caption(f"Source quotation: {claim.get('supporting_quotation', '')}")
