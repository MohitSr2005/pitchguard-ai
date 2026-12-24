"""Welcome dashboard and product feature overview."""

import streamlit as st


def render_welcome() -> None:
    st.markdown('<div class="hero-eyebrow"><span></span> PITCH DECK INTELLIGENCE</div>', unsafe_allow_html=True)
    st.markdown('<h1 class="hero-title">Startup Intelligence,<br/><span>Backed by Evidence.</span></h1>', unsafe_allow_html=True)
    st.markdown(
        '<p class="hero-copy">Analyze pitch decks, uncover inconsistencies, and evaluate claims with AI.</p>',
        unsafe_allow_html=True,
    )

    feature_data = [
        ("◒", "Financial Intelligence", "Surface revenue, user metrics, and funding asks with slide-level context.", "feature-indigo"),
        ("⌕", "Claim Verification", "See which business claims are supported, partial, or still unverified.", "feature-blue"),
        ("⇄", "Consistency Analysis", "Compare related metrics across the deck and flag potential conflicts.", "feature-slate"),
    ]
    columns = st.columns(3, gap="medium")
    for column, (symbol, title, description, color) in zip(columns, feature_data):
        with column:
            st.markdown(
                f'<div class="feature-card"><div class="feature-icon {color}">{symbol}</div><div class="feature-title">{title}</div><div class="feature-copy">{description}</div></div>',
                unsafe_allow_html=True,
            )

    st.markdown('<div class="workflow-title">A clearer read in three steps</div>', unsafe_allow_html=True)
    steps = [
        ("01", "Upload your deck", "Share a PDF up to 20 MB."),
        ("02", "Analyze the story", "Metrics and claims are extracted page by page."),
        ("03", "Review the evidence", "Explore source slides and risk findings."),
    ]
    columns = st.columns(3, gap="medium")
    for column, (number, title, copy) in zip(columns, steps):
        with column:
            st.markdown(
                f'<div class="workflow-step"><span class="step-number">{number}</span><div><strong>{title}</strong><small>{copy}</small></div></div>',
                unsafe_allow_html=True,
            )
