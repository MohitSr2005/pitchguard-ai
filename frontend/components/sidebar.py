"""Sidebar navigation for PitchGuard AI."""

import streamlit as st


def render_sidebar(current_page: str) -> str:
    with st.sidebar:
        st.markdown(
            '<div class="brand-lockup"><div class="brand-mark">P</div><div><div class="brand-name">PitchGuard AI</div><div class="brand-subtitle">STARTUP INTELLIGENCE</div></div></div>',
            unsafe_allow_html=True,
        )
        st.markdown('<div class="sidebar-rule"></div>', unsafe_allow_html=True)
        pages = ["Dashboard", "New Analysis", "Analysis Results", "About"]
        icons = {
            "Dashboard": ":material/grid_view:",
            "New Analysis": ":material/add_circle:",
            "Analysis Results": ":material/analytics:",
            "About": ":material/info:",
        }
        if "sidebar_page" not in st.session_state:
            st.session_state["sidebar_page"] = current_page if current_page in pages else "Dashboard"
        selected = st.radio(
            "Navigation",
            pages,
            format_func=lambda value: f"{icons[value]}  {value}",
            label_visibility="collapsed",
            key="sidebar_page",
        )
        st.markdown('<div class="sidebar-bottom"></div>', unsafe_allow_html=True)
        st.markdown(
            '<div class="privacy-note"><span class="privacy-icon">◈</span><span>Evidence stays connected<br/>to its source slide.</span></div>',
            unsafe_allow_html=True,
        )
        st.caption("PitchGuard AI  ·  MVP")
    return selected
