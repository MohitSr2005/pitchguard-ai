"""Consistency and risk finding cards."""

from __future__ import annotations

from html import escape
from typing import Any

import streamlit as st


def render_consistency_findings(findings: list[dict[str, Any]]) -> None:
    st.markdown('<div class="section-heading report-section"><div><div class="section-kicker">DETERMINISTIC REVIEW</div><h2>Consistency & Risk Analysis</h2></div></div>', unsafe_allow_html=True)
    if not findings:
        st.markdown(
            '<div class="empty-state"><div class="empty-state-mark">✓</div><div><strong>No inconsistencies identified in the analyzed metrics.</strong><small>Comparable figures were checked across the deck.</small></div></div>',
            unsafe_allow_html=True,
        )
        return

    for index, finding in enumerate(findings, start=1):
        severity = str(finding.get("severity", "low")).casefold()
        category = str(finding.get("category", "metric")).title()
        title = finding.get("metric_name") or f"{category} inconsistency {index}"
        with st.container(border=True):
            top = st.columns([4, 1])
            with top[0]:
                st.markdown(f"### {title}")
            with top[1]:
                st.markdown(f'<div class="severity severity-{escape(severity)}">{escape(severity.title())} severity</div>', unsafe_allow_html=True)
            st.markdown(f"{finding.get('explanation', '')}")
            first, second = st.columns(2)
            with first:
                st.markdown(f"**First value · slide {finding.get('first_slide', '—')}**")
                st.markdown(f"`{finding.get('first_value', '—')}`")
                st.caption(finding.get("first_evidence", ""))
            with second:
                st.markdown(f"**Conflicting value · slide {finding.get('conflicting_slide', '—')}**")
                st.markdown(f"`{finding.get('conflicting_value', '—')}`")
                st.caption(finding.get("conflicting_evidence", ""))
            if finding.get("recommendation"):
                st.info(f"Suggested review: {finding['recommendation']}")
