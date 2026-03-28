import streamlit as st
import pandas as pd

try:
    from google import genai
    _SDK = "new"
except ImportError:
    try:
        import google.generativeai as _legacy_genai
        _SDK = "legacy"
    except ImportError:
        _SDK = "none"
        
GEMINI_MODEL = "gemini-2.5-flash"

_NETWORK_ERRORS = (
    "getaddrinfo failed",
    "name or service not known",
    "failed to establish a new connection",
    "connection refused",
    "network is unreachable",
    "timed out",
    "ssl",
    "errno 11001",
    "errno 11002",
    "errno -2",
    "errno -3",
)


def configure_gemini(api_key: str) -> bool:
    if _SDK == "none":
        st.error("Neither google-genai nor google-generativeai is installed.\nRun: pip install google-genai")
        return False
    try:
        if _SDK == "new":
            client = genai.Client(api_key=api_key)
            st.session_state["_genai_client"] = client
        else:
            _legacy_genai.configure(api_key=api_key)
        st.session_state["api_key_configured"] = True
        st.session_state["gemini_api_key"] = api_key
        return True
    except Exception as exc:
        st.error(f"Gemini configuration failed: {exc}")
        return False


def _offline_response(user_question: str, df: pd.DataFrame) -> str:
    q = user_question.lower()
    price_col = "MEDIAN_SALE_PRICE"

    if df.empty or price_col not in df.columns:
        return "No price data available for the current filter selection."

    has_city  = "CITY" in df.columns
    has_state = "STATE_CODE" in df.columns
    label = (
        lambda row: f"{row.get('CITY','?')}, {row.get('STATE_CODE','?')}"
        if has_city and has_state
        else str(row.get("CITY", row.get("STATE_CODE", "?")))
    )

    if any(w in q for w in ["cheap", "affordable", "lowest", "budget"]):
        top = df.nsmallest(5, price_col)[
            [c for c in ["CITY", "STATE_CODE", price_col] if c in df.columns]
        ]
        lines = [f"  * {label(r)}: ${r[price_col]:,.0f}" for _, r in top.iterrows()]
        return "**5 Cheapest Markets (latest data)**\n\n" + "\n".join(lines)

    if any(w in q for w in ["expensive", "luxury", "highest", "premium"]):
        top = df.nlargest(5, price_col)[
            [c for c in ["CITY", "STATE_CODE", price_col] if c in df.columns]
        ]
        lines = [f"  * {label(r)}: ${r[price_col]:,.0f}" for _, r in top.iterrows()]
        return "**5 Most Expensive Markets (latest data)**\n\n" + "\n".join(lines)

    if any(w in q for w in ["grow", "rising", "increase", "up"]) and "MEDIAN_SALE_PRICE_YOY" in df.columns:
        top = df[df["MEDIAN_SALE_PRICE_YOY"] > 0].nlargest(5, "MEDIAN_SALE_PRICE_YOY")[
            [c for c in ["CITY", "STATE_CODE", price_col, "MEDIAN_SALE_PRICE_YOY"] if c in df.columns]
        ]
        lines = [f"  * {label(r)}: +{r['MEDIAN_SALE_PRICE_YOY']*100:.1f}% YoY (${r[price_col]:,.0f})" for _, r in top.iterrows()]
        return "**Top 5 Growing Markets (YoY)**\n\n" + "\n".join(lines)

    if any(w in q for w in ["declin", "falling", "decrease", "down"]) and "MEDIAN_SALE_PRICE_YOY" in df.columns:
        top = df[df["MEDIAN_SALE_PRICE_YOY"] < 0].nsmallest(5, "MEDIAN_SALE_PRICE_YOY")[
            [c for c in ["CITY", "STATE_CODE", price_col, "MEDIAN_SALE_PRICE_YOY"] if c in df.columns]
        ]
        lines = [f"  * {label(r)}: {r['MEDIAN_SALE_PRICE_YOY']*100:.1f}% YoY (${r[price_col]:,.0f})" for _, r in top.iterrows()]
        return "**Top 5 Declining Markets (YoY)**\n\n" + "\n".join(lines)

    avg    = df[price_col].mean()
    median = df[price_col].median()
    count  = len(df)
    yoy_avg = df["MEDIAN_SALE_PRICE_YOY"].mean() * 100 if "MEDIAN_SALE_PRICE_YOY" in df.columns else None
    yoy_str = f"\n  * Average YoY Change: {yoy_avg:.1f}%" if yoy_avg is not None else ""

    return (
        f"**Market Summary ({count:,} records)**\n\n"
        f"  * Average Sale Price: ${avg:,.0f}\n"
        f"  * Median Sale Price: ${median:,.0f}\n"
        f"  * Highest Price: ${df[price_col].max():,.0f}\n"
        f"  * Lowest Price: ${df[price_col].min():,.0f}"
        f"{yoy_str}\n\n"
        "_Try asking: 'cheapest cities', 'luxury markets', 'growing areas', or 'declining markets'_"
    )


def _build_prompt(
    user_question: str,
    ctx: pd.DataFrame,
    active_state: str = "All",
    active_property_type: str = "All",
) -> str:
    has = len(ctx) > 0

    state_col = "STATE_CODE" if "STATE_CODE" in ctx.columns else (
                "STATE"      if "STATE"      in ctx.columns else None)

    states = (
        ctx[state_col].dropna().astype(str).unique().tolist()[:10]
        if has and state_col else []
    )
    pt = (
        ctx["PROPERTY_TYPE"].dropna().astype(str).unique().tolist()
        if has and "PROPERTY_TYPE" in ctx.columns else []
    )

    prices = ctx["MEDIAN_SALE_PRICE"].dropna() if has and "MEDIAN_SALE_PRICE" in ctx.columns else pd.Series(dtype=float)
    avg_p  = prices.mean() if len(prices) else 0
    max_p  = prices.max()  if len(prices) else 0
    min_p  = prices.min()  if len(prices) else 0

    show_cols = [c for c in [
        "CITY", "STATE_CODE", "STATE", "PROPERTY_TYPE",
        "MEDIAN_SALE_PRICE", "MEDIAN_SALE_PRICE_YOY",
        "MEDIAN_DOM", "INVENTORY", "HOMES_SOLD", "PERIOD_BEGIN",
    ] if c in ctx.columns]
    sample = ctx[show_cols].head(10).to_dict("records") if has else []

    filter_desc = []
    if active_state != "All":
        filter_desc.append(f"State: {active_state}")
    if active_property_type != "All":
        filter_desc.append(f"Property type: {active_property_type}")
    filter_str = (
        " | ".join(filter_desc)
        if filter_desc
        else "No filters active — all states and property types"
    )

    return f"""You are an expert US housing market analyst.
The user is viewing a housing dashboard with these active filters:
  {filter_str}

Analyse the data below (which already reflects those filters) and answer the question
with concrete numbers and concise insights.

=== DATA SNAPSHOT ===
Records         : {len(ctx):,}
States present  : {states}
Property types  : {pt}
Avg price       : ${avg_p:,.0f}
Max price       : ${max_p:,.0f}
Min price       : ${min_p:,.0f}
Sample rows     : {sample}

=== USER QUESTION ===
{user_question}

=== RULES ===
- Be concise (300 words max).
- Lead with the key finding.
- Use specific numbers and percentages from the data snapshot above.
- Reference the active filters when relevant (e.g. "In {active_state}...").
- If data is insufficient to answer, say so clearly.
"""


def get_ai_response(
    user_question: str,
    context_df: pd.DataFrame,
    active_state: str = "All",
    active_property_type: str = "All",
) -> str:
    if not st.session_state.get("api_key_configured"):
        note = "_(Gemini not configured — showing data analysis)_\n\n"
        return note + _offline_response(user_question, context_df)

    if _SDK == "none":
        return "google-genai package not installed. Run: pip install google-genai"

    prompt = _build_prompt(user_question, context_df, active_state, active_property_type)

    try:
        if _SDK == "new":
            client: genai.Client = st.session_state["_genai_client"]
            response = client.models.generate_content(model=GEMINI_MODEL, contents=prompt)
            return response.text
        else:
            model = _legacy_genai.GenerativeModel(GEMINI_MODEL)
            return model.generate_content(prompt).text

    except Exception as exc:
        err_lower = str(exc).lower()
        if any(sig in err_lower for sig in _NETWORK_ERRORS):
            note = (
                "Could not reach Gemini API (network unavailable). "
                "Showing offline data analysis instead:_\n\n"
            )
            return note + _offline_response(user_question, context_df)

        return (
            f"**Gemini API error:** {exc}\n\n"
            "**Offline analysis:**\n\n" + _offline_response(user_question, context_df)
        )