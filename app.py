import streamlit as st

st.set_page_config(
    page_title="AI Housing Market Insights",
    page_icon="🏠",
    layout="wide",
    initial_sidebar_state="expanded",
)

from data_loader import load_tsv, get_filter_options, apply_filters
from ai_assistant import configure_gemini
import ui_components as ui

def _init_session() -> None:
    """
    Pre-seed every session_state key we use so that Streamlit never raises
    the 'Did you forget to initialize it?' KeyError on first run.
    """
    defaults = {
        "chat_history": [],
        "api_key_configured": False,
        "gemini_api_key": "",
        "_last_api_key": "",
        "sb_tsv_path": "city_market_tracker.tsv",
        "sb_state": "All",
        "sb_property_type": "All",
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


def main() -> None:
    _init_session()

    ui.inject_css()
    ui.render_header()

    ui.render_sidebar_path_only()

    tsv_path = st.session_state["sb_tsv_path"]
    try:
        df_full = load_tsv(tsv_path)
    except FileNotFoundError as exc:
        st.error(str(exc))
        st.stop()
    except Exception as exc:
        st.error(f"Unexpected error loading data: {exc}")
        st.stop()

    filter_opts = get_filter_options(df_full)
    api_key = ui.render_sidebar_filters(filter_opts)

    if api_key and api_key != st.session_state["_last_api_key"]:
        if configure_gemini(api_key):
            st.session_state["_last_api_key"] = api_key
            st.sidebar.success("Gemini API key configured!")

    selected_state = st.session_state.get("sb_state", "All")
    selected_property_type = st.session_state.get("sb_property_type", "All")
    filtered_df = apply_filters(df_full, selected_state, selected_property_type)
    price_df = filtered_df.dropna(subset=["MEDIAN_SALE_PRICE"])

    if len(price_df) == 0:
        st.warning(
            "No records with price data match the current filters. "
            "Try adjusting the State or Property Type."
        )
        ui.render_footer()
        return

    ui.render_metrics(filtered_df)
    st.markdown("---")

    tab1, tab2, tab3, tab4 = st.tabs(
        ["Visualizations", "AI Chat", "Data Table", "Advanced Analytics"]
    )
    with tab1:
        ui.render_visualizations_tab(filtered_df)
    with tab2:
        ui.render_chat_tab(filtered_df)
    with tab3:
        ui.render_data_table_tab(filtered_df)
    with tab4:
        ui.render_advanced_analytics_tab(filtered_df)

    ui.render_footer()


if __name__ == "__main__":
    main()
