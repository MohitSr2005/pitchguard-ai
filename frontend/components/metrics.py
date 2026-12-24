"""Summary and extracted financial metric presentation."""

from __future__ import annotations

from html import escape
from typing import Any

import streamlit as st


def _pill(text: str, kind: str = "neutral") -> str:
    return f'<span class="pill pill-{escape(kind)}">{escape(text)}</span>'


def _amount(amount: Any, currency: Any = None) -> str:
    value = str(amount or "Not identified in deck")
    currency_text = str(currency or "")
    if not currency_text or value.startswith(currency_text):
        return escape(value)
    return escape(f"{currency_text}{value}" if currency_text in {"$", "€", "£", "₹"} else f"{currency_text} {value}")


def _metric_detail(label: str, value: Any) -> str:
    return f'<div class="metric-detail"><span>{escape(label)}</span><strong>{escape(str(value))}</strong></div>'


def render_summary(report: dict[str, Any]) -> None:
    summary = report.get("analysis_summary", {})
    st.markdown('<div class="section-heading"><div><div class="section-kicker">AT A GLANCE</div><h2>Executive summary</h2></div></div>', unsafe_allow_html=True)
    items = [
        ("↗", "Revenue metrics", summary.get("revenue_metric_count", "—"), "Found in deck"),
        ("◉", "User metrics", summary.get("user_metric_count", "—"), "Found in deck"),
        ("✓", "Assessed claims", summary.get("claim_assessment_count", "—"), "Evidence reviewed"),
        ("!", "Unsupported", summary.get("unsupported_claim_count", "—"), "Claims without support"),
        ("⇄", "Inconsistencies", summary.get("inconsistency_count", "—"), "Potential conflicts"),
    ]
    cols = st.columns(len(items), gap="small")
    for column, (icon, label, value, caption) in zip(cols, items):
        with column:
            st.markdown(
                f'<div class="summary-card"><div class="summary-card-top"><span class="summary-icon">{escape(icon)}</span><span class="summary-label">{escape(label)}</span></div><div class="summary-value">{escape(str(value))}</div><div class="summary-caption">{escape(caption)}</div></div>',
                unsafe_allow_html=True,
            )
    funding = report.get("funding_ask")
    if funding:
        funding_text = _amount(funding.get("amount"), funding.get("currency"))
        funding_detail = f"Funding ask identified · {funding_text}"
    else:
        funding_detail = "Funding ask not identified in deck"
    st.markdown(f'<div class="funding-line"><span class="funding-dot"></span>{funding_detail}</div>', unsafe_allow_html=True)


def _render_revenue_cards(metrics: list[dict[str, Any]]) -> None:
    if not metrics:
        st.markdown('<div class="metric-empty">Not identified in deck</div>', unsafe_allow_html=True)
        return
    for item in metrics:
        amount = _amount(item.get("amount"), item.get("currency"))
        period = item.get("reporting_period") or "Period not specified"
        ambiguous = item.get("is_ambiguous") or item.get("value_status") == "ambiguous"
        status = _pill("Ambiguous", "warning") if ambiguous else _pill(str(item.get("value_status", "Not specified")).replace("_", " ").title(), "neutral")
        st.markdown(
            f'<div class="metric-card"><div class="metric-card-top"><span class="metric-kind">{escape(str(item.get("metric_type", "Revenue")))}</span>{status}</div><div class="metric-number">{amount}</div>{_metric_detail("Reporting period", period)}{_metric_detail("Source slide", item.get("source_slide", "—"))}<div class="metric-evidence">“{escape(str(item.get("supporting_quotation", "")))}”</div></div>',
            unsafe_allow_html=True,
        )


def _render_user_cards(metrics: list[dict[str, Any]]) -> None:
    if not metrics:
        st.markdown('<div class="metric-empty">Not identified in deck</div>', unsafe_allow_html=True)
        return
    for item in metrics:
        st.markdown(
            f'<div class="metric-card"><div class="metric-card-top"><span class="metric-kind">{escape(str(item.get("metric_type", "User metric")))}</span>{_pill("Ambiguous", "warning") if item.get("is_ambiguous") else ""}</div><div class="metric-number">{escape(str(item.get("count", "—")))}</div>{_metric_detail("Metric type", item.get("metric_type", "—"))}{_metric_detail("Source slide", item.get("source_slide", "—"))}<div class="metric-evidence">“{escape(str(item.get("supporting_quotation", "")))}”</div></div>',
            unsafe_allow_html=True,
        )


def _render_funding_card(funding: dict[str, Any] | None) -> None:
    if not funding:
        st.markdown('<div class="metric-empty">Not identified in deck</div>', unsafe_allow_html=True)
        return
    st.markdown(
        f'<div class="metric-card"><div class="metric-card-top"><span class="metric-kind">Funding ask</span>{_pill("Ambiguous", "warning") if funding.get("is_ambiguous") else ""}</div><div class="metric-number">{_amount(funding.get("amount"), funding.get("currency"))}</div>{_metric_detail("Funding stage", funding.get("funding_stage") or "Not specified")}{_metric_detail("Source slide", funding.get("source_slide", "—"))}<div class="metric-evidence">“{escape(str(funding.get("supporting_quotation", "")))}”</div></div>',
        unsafe_allow_html=True,
    )


def render_financial_metrics(report: dict[str, Any]) -> None:
    st.markdown('<div class="section-heading metrics-heading"><div><div class="section-kicker">EXTRACTED SIGNALS</div><h2>Financial & customer metrics</h2></div></div>', unsafe_allow_html=True)
    columns = st.columns(3, gap="medium")
    sections = [
        ("Revenue", lambda: _render_revenue_cards(report.get("revenue_metrics", []))),
        ("Users & customers", lambda: _render_user_cards(report.get("user_metrics", []))),
        ("Funding ask", lambda: _render_funding_card(report.get("funding_ask"))),
    ]
    for column, (title, render) in zip(columns, sections):
        with column:
            st.markdown(f'<div class="metric-column-title">{escape(title)}</div>', unsafe_allow_html=True)
            render()
