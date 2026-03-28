import streamlit as st
import pandas as pd

import charts
from ai_assistant import get_ai_response
from data_loader import parse_query


CUSTOM_CSS = """
<style>
.stApp {
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
}
div[data-testid="stMetricValue"] {
    font-size: 26px;
    font-weight: bold;
    color: black !important;
}
.chat-message {
    padding: 14px 18px;
    border-radius: 10px;
    margin: 8px 0;
    line-height: 1.6;
    color: black !important;
}
.user-message {
    background: #e3f2fd;
    margin-left: 15%;
    color: black !important;
}
.assistant-message {
    background: #eeeeee;
    margin-right: 15%;
    color: black !important;
}
.chat-message b, .chat-message span, .chat-message p {
    color: black !important;
}
.filter-badge {
    background: #fff3cd;
    border: 1px solid #ffc107;
    border-radius: 8px;
    padding: 8px 12px;
    margin: 4px 0 10px 0;
    font-size: 13px;
    color: #555 !important;
}
.stButton > button {
    width: 100%;
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
    color: white;
    border: none;
    border-radius: 8px;
    font-weight: bold;
    padding: 10px 18px;
}
.stButton > button:hover {
    box-shadow: 0 6px 14px rgba(102,126,234,0.45);
}
h1, h2, h3 { color: white; }
.stSelectbox label, .stMultiSelect label, .stTextInput label {
    color: white !important;
    font-weight: bold;
}
input, textarea { color: white !important; }
[data-testid="stDataFrame"] { color: black !important; }
</style>
"""


def inject_css() -> None:
    st.markdown(CUSTOM_CSS, unsafe_allow_html=True)


def render_header() -> None:
    st.markdown(
        "<h1 style='text-align:center;'>🏠 AI Housing Market Insights</h1>",
        unsafe_allow_html=True,
    )
    st.markdown(
        "<p style='text-align:center;font-size:18px;'>"
        "Powered by Gemini AI • Real-time Market Analysis</p>",
        unsafe_allow_html=True,
    )


def render_sidebar_path_only() -> None:
    with st.sidebar:
        st.markdown("### Data File")
        st.text_input("TSV file path", key="sb_tsv_path")
        st.markdown("---")


def render_sidebar_filters(filter_options: dict) -> str:
    with st.sidebar:
        st.markdown("### 🔑 Gemini API Key")
        api_key = st.text_input(
            "Enter API key",
            type="password",
            value=st.session_state.get("gemini_api_key", ""),
        )

        st.markdown("---")
        st.markdown("### Data Filters")

        states = ["All"] + filter_options.get("states", [])
        st.selectbox("Select State", options=states, key="sb_state")

        prop_types = ["All"] + filter_options.get("property_types", [])
        st.selectbox("Select Property Type", options=prop_types, key="sb_property_type")

        st.markdown("---")
        st.markdown("### Quick Filters")

        quick = {
            "Single Family Homes": "Single Family Residential",
            "Condos": "Condo/Co-op",
            "Townhouses": "Townhouse",
            "Multi-Family": "Multi-Family (2-4 Unit)",
            "All Types": "All",
        }

        for label, value in quick.items():
            if st.button(label):
                st.session_state["sb_property_type"] = value
                st.rerun()

        st.markdown("---")
        if st.session_state.get("api_key_configured"):
            st.success("Gemini connected")
        else:
            st.info("Gemini key optional — offline mode enabled.")

    return api_key


def render_metrics(df: pd.DataFrame) -> None:
    price_df = df.dropna(subset=["MEDIAN_SALE_PRICE"])
    c1, c2, c3, c4, c5 = st.columns(5)
    with c1:
        st.metric("Avg Price", f"${price_df['MEDIAN_SALE_PRICE'].mean():,.0f}")
    with c2:
        st.metric("Max Price", f"${price_df['MEDIAN_SALE_PRICE'].max():,.0f}")
    with c3:
        st.metric("Min Price", f"${price_df['MEDIAN_SALE_PRICE'].min():,.0f}")
    with c4:
        yoy = price_df["MEDIAN_SALE_PRICE_YOY"].mean() * 100
        st.metric("YoY Growth", f"{yoy:.1f}%")
    with c5:
        st.metric("Records", len(df))


def _plot(fig):
    try:
        st.plotly_chart(fig, width="stretch")
    except Exception:
        st.plotly_chart(fig, use_container_width=True)


def render_visualizations_tab(df: pd.DataFrame) -> None:
    price_df = df.dropna(subset=["MEDIAN_SALE_PRICE"])
    col1, col2 = st.columns(2)
    with col1:
        st.subheader("State Prices")
        _plot(charts.state_bar_chart(price_df))
    with col2:
        st.subheader("Property Types")
        _plot(charts.property_type_pie(df))
    st.subheader("Days on Market")
    _plot(charts.dom_trend_chart(df))


def _build_filter_badge(parsed: dict) -> str:
    """Return an HTML badge describing what was auto-extracted from the query."""
    tags = []
    if parsed.get("city"):
        tags.append(f"City: <b>{parsed['city']}</b>")
    if parsed.get("state_code"):
        tags.append(f"State: <b>{parsed['state_code']}</b>")
    if parsed.get("property_type"):
        tags.append(f"Type: <b>{parsed['property_type']}</b>")
    if parsed.get("price_min"):
        tags.append(f"Min: <b>${parsed['price_min']:,.0f}</b>")
    if parsed.get("price_max"):
        tags.append(f"Max: <b>${parsed['price_max']:,.0f}</b>")
    if parsed.get("intent"):
        intent_labels = {
            "cheapest":  "Showing: cheapest markets",
            "priciest":  "Showing: most expensive markets",
            "growing":   "Showing: fastest-growing markets",
            "declining": "Showing: declining markets",
            "inventory": "Showing: highest inventory",
            "dom":       "Showing: fastest-selling markets",
        }
        tags.append(intent_labels.get(parsed["intent"], f"Intent: {parsed['intent']}"))

    n = len(parsed["filtered_df"])
    tags.append(f"Rows used: <b>{n}</b>")

    if not tags:
        return ""
    return (
        '<div class="filter-badge"><b>Auto-detected filters:</b> '
        + " &nbsp;|&nbsp; ".join(tags)
        + "</div>"
    )


def render_chat_tab(filtered_df: pd.DataFrame) -> None:
    """
    AI chat tab with automatic keyword-based data filtering.

    Flow:
      1. User types a question.
      2. parse_query() extracts city / state / property type / price range /
         intent / top-N directly from the message text.
      3. A filter-badge is stored with the assistant reply so the user always
         sees what data slice the answer is based on.
      4. The extracted filters + active sidebar filters are passed to
         get_ai_response for a fully context-aware prompt.
    """
    st.subheader("AI Market Assistant")

    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []

    active_state = st.session_state.get("sb_state", "All")
    active_pt    = st.session_state.get("sb_property_type", "All")

    scope_parts = []
    if active_state != "All":
        scope_parts.append(f"**State:** {active_state}")
    if active_pt != "All":
        scope_parts.append(f"**Type:** {active_pt}")
    if scope_parts:
        st.info(f"Dashboard scope — {' | '.join(scope_parts)}. "
                "Your question can narrow this further (e.g. 'condos in TX under 300k').")
    else:
        st.info("No sidebar filters active. You can ask for any city, state, "
                "property type, or price range directly in your question.")

    for msg in st.session_state.chat_history:
        if msg["role"] == "user":
            st.markdown(
                f'<div class="chat-message user-message"><b>👤 You:</b> {msg["content"]}</div>',
                unsafe_allow_html=True,
            )
        else:
            if msg.get("badge"):
                st.markdown(msg["badge"], unsafe_allow_html=True)
            st.markdown(
                f'<div class="chat-message assistant-message">'
                f'<b>Assistant:</b> {msg["content"]}</div>',
                unsafe_allow_html=True,
            )

    user_input = st.text_input(
        "Ask about any city, state, price range, or market trend…",
        placeholder='e.g. "cheapest condos in TX" or "top 5 growing markets in California"',
    )

    if st.button("Send"):
        if user_input.strip():
            st.session_state.chat_history.append(
                {"role": "user", "content": user_input}
            )

            price_df = filtered_df.dropna(subset=["MEDIAN_SALE_PRICE"])

            parsed  = parse_query(price_df, user_input)
            context = parsed["filtered_df"]
            badge   = _build_filter_badge(parsed)

            effective_state = parsed["state_code"] or active_state
            effective_pt    = parsed["property_type"] or active_pt

            reply = get_ai_response(
                user_question=user_input,
                context_df=context,
                active_state=effective_state,
                active_property_type=effective_pt,
            )

            st.session_state.chat_history.append(
                {"role": "assistant", "content": reply, "badge": badge}
            )
            st.rerun()

    if st.button("Clear Chat"):
        st.session_state.chat_history = []
        st.rerun()


def render_data_table_tab(df: pd.DataFrame) -> None:
    st.subheader("Data Table")
    st.dataframe(df, use_container_width=True)
    csv = df.to_csv(index=False)
    st.download_button("Download CSV", csv, "data.csv")


def render_advanced_analytics_tab(df: pd.DataFrame) -> None:
    price_df = df.dropna(subset=["MEDIAN_SALE_PRICE"])
    col1, col2 = st.columns(2)
    with col1:
        _plot(charts.yoy_histogram(price_df))
    with col2:
        _plot(charts.price_vs_inventory_scatter(price_df))
    _plot(charts.top_performers_bar(price_df))

def render_footer() -> None:
    st.markdown("---")
    st.markdown(
        "<p style='text-align:center;'>Built with Streamlit & Gemini</p>",
        unsafe_allow_html=True,
    )