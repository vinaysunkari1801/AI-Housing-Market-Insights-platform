import os
import re
import pandas as pd
import streamlit as st

KEEP_COLS = [
    "PERIOD_BEGIN",
    "PERIOD_END",
    "CITY",
    "STATE",
    "STATE_CODE",
    "PROPERTY_TYPE",
    "MEDIAN_SALE_PRICE",
    "MEDIAN_LIST_PRICE",
    "MEDIAN_SALE_PRICE_YOY",
    "MEDIAN_SALE_PRICE_MOM",
    "HOMES_SOLD",
    "INVENTORY",
    "MEDIAN_DOM",
    "MEDIAN_PPSF",
]

NUMERIC_COLS = [
    "MEDIAN_SALE_PRICE",
    "MEDIAN_LIST_PRICE",
    "MEDIAN_SALE_PRICE_YOY",
    "MEDIAN_SALE_PRICE_MOM",
    "HOMES_SOLD",
    "INVENTORY",
    "MEDIAN_DOM",
    "MEDIAN_PPSF",
]

CATEGORY_COLS = ["CITY", "STATE", "STATE_CODE", "PROPERTY_TYPE"]
DATE_COLS     = ["PERIOD_BEGIN", "PERIOD_END"]

_STATE_NAME_TO_CODE = {
    "alabama": "AL", "alaska": "AK", "arizona": "AZ", "arkansas": "AR",
    "california": "CA", "colorado": "CO", "connecticut": "CT", "delaware": "DE",
    "florida": "FL", "georgia": "GA", "hawaii": "HI", "idaho": "ID",
    "illinois": "IL", "indiana": "IN", "iowa": "IA", "kansas": "KS",
    "kentucky": "KY", "louisiana": "LA", "maine": "ME", "maryland": "MD",
    "massachusetts": "MA", "michigan": "MI", "minnesota": "MN",
    "mississippi": "MS", "missouri": "MO", "montana": "MT", "nebraska": "NE",
    "nevada": "NV", "new hampshire": "NH", "new jersey": "NJ",
    "new mexico": "NM", "new york": "NY", "north carolina": "NC",
    "north dakota": "ND", "ohio": "OH", "oklahoma": "OK", "oregon": "OR",
    "pennsylvania": "PA", "rhode island": "RI", "south carolina": "SC",
    "south dakota": "SD", "tennessee": "TN", "texas": "TX", "utah": "UT",
    "vermont": "VT", "virginia": "VA", "washington": "WA",
    "west virginia": "WV", "wisconsin": "WI", "wyoming": "WY",
    "district of columbia": "DC", "washington dc": "DC",
}
_STATE_CODE_SET = set(_STATE_NAME_TO_CODE.values())

_PROP_TYPE_KEYWORDS = {
    "single family": "Single Family Residential",
    "single-family": "Single Family Residential",
    "sfr":           "Single Family Residential",
    "house":         "Single Family Residential",
    "home":          "Single Family Residential",
    "condo":         "Condo/Co-op",
    "co-op":         "Condo/Co-op",
    "coop":          "Condo/Co-op",
    "townhouse":     "Townhouse",
    "townhome":      "Townhouse",
    "town house":    "Townhouse",
    "multi-family":  "Multi-Family (2-4 Unit)",
    "multifamily":   "Multi-Family (2-4 Unit)",
    "duplex":        "Multi-Family (2-4 Unit)",
    "triplex":       "Multi-Family (2-4 Unit)",
    "land":          "Land",
    "lot":           "Land",
}

_INTENT_KEYWORDS = {
    "cheap":      "cheapest",
    "affordable": "cheapest",
    "lowest":     "cheapest",
    "budget":     "cheapest",
    "cheapest":   "cheapest",
    "expensive":  "priciest",
    "luxury":     "priciest",
    "premium":    "priciest",
    "highest":    "priciest",
    "priciest":   "priciest",
    "most expensive": "priciest",
    "growing":    "growing",
    "growth":     "growing",
    "rising":     "growing",
    "increase":   "growing",
    "appreciation":"growing",
    "hot market": "growing",
    "declining":  "declining",
    "falling":    "declining",
    "decrease":   "declining",
    "depreciation":"declining",
    "slow market":"declining",
    "inventory":  "inventory",
    "supply":     "inventory",
    "days on market": "dom",
    "dom":        "dom",
    "how long":   "dom",
    "how fast":   "dom",
    "quick sale": "dom",
    "fast sale":  "dom",
}


def _parse_price(token: str) -> float | None:
    """Convert tokens like '300k', '1.5m', '500000' → float dollars."""
    t = token.lower().replace(",", "").replace("$", "").strip()
    try:
        if t.endswith("m"):
            return float(t[:-1]) * 1_000_000
        if t.endswith("k"):
            return float(t[:-1]) * 1_000
        return float(t)
    except ValueError:
        return None


def _extract_price_range(q: str) -> tuple[float | None, float | None]:
    """
    Detect price range mentions in the query.
    Handles patterns like:
      "between 300k and 600k"
      "under 500k" / "below 400000"
      "above 1m" / "over 800k"
      "$300k–$600k"
    Returns (min_price, max_price) — either can be None.
    """
    q2 = q.replace("–", " to ").replace("-", " to ")

    m = re.search(
        r"between\s+([\$\d\.]+[km]?)\s+and\s+([\$\d\.]+[km]?)", q2
    ) or re.search(
        r"([\$\d\.]+[km]?)\s+to\s+([\$\d\.]+[km]?)", q2
    )
    if m:
        lo = _parse_price(m.group(1))
        hi = _parse_price(m.group(2))
        if lo and hi:
            return (lo, hi)

    m = re.search(r"(?:under|below|less than|cheaper than)\s+([\$\d\.]+[km]?)", q2)
    if m:
        hi = _parse_price(m.group(1))
        if hi:
            return (None, hi)

    m = re.search(r"(?:above|over|more than|greater than)\s+([\$\d\.]+[km]?)", q2)
    if m:
        lo = _parse_price(m.group(1))
        if lo:
            return (lo, None)

    return (None, None)


def _extract_top_n(q: str) -> int:
    """Extract top-N from 'top 5', 'best 10', 'show me 3', etc. Defaults to 10."""
    m = re.search(r"(?:top|best|show\s+me|find|give\s+me)\s+(\d+)", q)
    if m:
        return int(m.group(1))
    m = re.search(r"(\d+)\s+(?:cities|markets|areas|states|places)", q)
    if m:
        return int(m.group(1))
    return 10


def _extract_state(q: str, available_codes: set[str]) -> str | None:
    """
    Try to find a US state in the query:
      1. Full name  ("california", "new york")
      2. 2-letter code ("CA", "NY") — only if it exists in the actual data
    Returns the 2-letter STATE_CODE or None.
    """
    for name in sorted(_STATE_NAME_TO_CODE, key=len, reverse=True):
        if name in q:
            return _STATE_NAME_TO_CODE[name]

    for m in re.finditer(r"\b([A-Z]{2})\b", q.upper()):
        code = m.group(1)
        if code in _STATE_CODE_SET and code in available_codes:
            return code

    return None


def _extract_city(q: str, available_cities: pd.Series) -> str | None:
    """
    Try to find a city name from the query against the actual data.
    Matches on lowercase stripped city names; longest match wins.

    Critically: skips any token that is itself a US state name or state code,
    so "cheapest cities in California" never sets city="California".
    Also skips single-word matches that are common English words used in
    intent phrases (e.g. "home", "house", "land") — those are property-type
    keywords, not city names.
    """
    state_words: set[str] = set(_STATE_NAME_TO_CODE.keys())         
    state_words |= {c.lower() for c in _STATE_CODE_SET}             
    prop_words: set[str] = set(_PROP_TYPE_KEYWORDS.keys())
    intent_words: set[str] = set(_INTENT_KEYWORDS.keys())
    excluded = state_words | prop_words | intent_words

    city_lower = available_cities.astype(str).str.lower().str.strip()
    city_map   = dict(zip(city_lower, available_cities.astype(str)))

    for city_lc in sorted(city_map.keys(), key=len, reverse=True):
        if city_lc in excluded:
            continue                      
        if city_lc in q:
            if len(city_lc) <= 2:       
                continue
            return city_map[city_lc]
    return None


def _extract_property_type(q: str) -> str | None:
    """Return normalised property-type string or None."""
    for kw in sorted(_PROP_TYPE_KEYWORDS, key=len, reverse=True):
        if kw in q:
            return _PROP_TYPE_KEYWORDS[kw]
    return None


def _extract_intent(q: str) -> str | None:
    """Return the dominant market-intent label or None."""
    for kw in sorted(_INTENT_KEYWORDS, key=len, reverse=True):
        if kw in q:
            return _INTENT_KEYWORDS[kw]
    return None

def parse_query(df: pd.DataFrame, query: str) -> dict:
    """
    Parse a natural-language query against the loaded DataFrame.

    Returns a dict with keys:
      city          str | None
      state_code    str | None
      property_type str | None
      intent        str | None   — cheapest / priciest / growing / declining / inventory / dom
      price_min     float | None
      price_max     float | None
      top_n         int          — defaults to 10
      filtered_df   pd.DataFrame — the resulting filtered slice (≤ top_n rows)
      summary       str          — human-readable description of what was extracted
    """
    q = query.lower()

    available_codes  = set(df["STATE_CODE"].dropna().astype(str).unique()) if "STATE_CODE" in df.columns else set()
    available_cities = df["CITY"].dropna() if "CITY" in df.columns else pd.Series(dtype=str)

    state_code    = _extract_state(q, available_codes)
    city          = _extract_city(q, available_cities)
    property_type = _extract_property_type(q)
    intent        = _extract_intent(q)
    price_min, price_max = _extract_price_range(q)
    top_n         = _extract_top_n(q)

    result = df.copy()

    if state_code and "STATE_CODE" in result.columns:
        result = result[result["STATE_CODE"].astype(str) == state_code]

    if city and "CITY" in result.columns:
        city_mask = result["CITY"].astype(str).str.lower().str.strip() == city.lower().strip()
        if city_mask.any():
            result = result[city_mask]
        else:
            city = None  

    if property_type and "PROPERTY_TYPE" in result.columns:
        result = result[
            result["PROPERTY_TYPE"].astype(str).str.contains(
                property_type.split("/")[0], case=False, na=False
            )
        ]

    if price_min is not None and "MEDIAN_SALE_PRICE" in result.columns:
        result = result[result["MEDIAN_SALE_PRICE"] >= price_min]

    if price_max is not None and "MEDIAN_SALE_PRICE" in result.columns:
        result = result[result["MEDIAN_SALE_PRICE"] <= price_max]

    if "MEDIAN_SALE_PRICE" in result.columns:
        if intent == "cheapest":
            result = result.nsmallest(top_n, "MEDIAN_SALE_PRICE")
        elif intent == "priciest":
            result = result.nlargest(top_n, "MEDIAN_SALE_PRICE")
        elif intent == "growing" and "MEDIAN_SALE_PRICE_YOY" in result.columns:
            result = result[result["MEDIAN_SALE_PRICE_YOY"] > 0].nlargest(top_n, "MEDIAN_SALE_PRICE_YOY")
        elif intent == "declining" and "MEDIAN_SALE_PRICE_YOY" in result.columns:
            result = result[result["MEDIAN_SALE_PRICE_YOY"] < 0].nsmallest(top_n, "MEDIAN_SALE_PRICE_YOY")
        elif intent == "inventory" and "INVENTORY" in result.columns:
            result = result.nlargest(top_n, "INVENTORY")
        elif intent == "dom" and "MEDIAN_DOM" in result.columns:
            result = result.nsmallest(top_n, "MEDIAN_DOM")
        else:
            result = result.head(top_n)
    else:
        result = result.head(top_n)

    parts = []
    if city:          parts.append(f"city='{city}'")
    if state_code:    parts.append(f"state='{state_code}'")
    if property_type: parts.append(f"type='{property_type}'")
    if price_min:     parts.append(f"price≥${price_min:,.0f}")
    if price_max:     parts.append(f"price≤${price_max:,.0f}")
    if intent:        parts.append(f"intent='{intent}'")
    summary = "Filters applied: " + ", ".join(parts) if parts else "No specific filters detected — using full dataset"

    return {
        "city":          city,
        "state_code":    state_code,
        "property_type": property_type,
        "intent":        intent,
        "price_min":     price_min,
        "price_max":     price_max,
        "top_n":         top_n,
        "filtered_df":   result,
        "summary":       summary,
    }


def filter_data_by_query(df: pd.DataFrame, query: str) -> pd.DataFrame:
    """
    Convenience wrapper — returns just the filtered DataFrame.
    Used by existing callers (ui_components, ai_assistant).
    """
    return parse_query(df, query)["filtered_df"]


@st.cache_data(show_spinner="📂 Loading housing data — please wait…")
def load_tsv(filepath: str) -> pd.DataFrame:
    if not os.path.exists(filepath):
        raise FileNotFoundError(
            f"TSV file not found at: '{filepath}'\n\n"
            "• Put 'city_market_tracker.tsv' in the same folder as app.py, OR\n"
            "• Enter the full path in the sidebar 'TSV file path' box."
        )

    header = pd.read_csv(filepath, sep="\t", nrows=0)
    header.columns = header.columns.str.strip().str.upper()
    available = set(header.columns)

    use_cols   = [c for c in KEEP_COLS   if c in available]
    cat_dtypes = {c: "category" for c in CATEGORY_COLS if c in available}

    chunks = []
    reader = pd.read_csv(
        filepath,
        sep="\t",
        usecols=use_cols,
        dtype=cat_dtypes,
        low_memory=True,
        on_bad_lines="skip",
        chunksize=100_000,
    )

    for chunk in reader:
        chunk.columns = chunk.columns.str.strip().str.upper()

        for col in DATE_COLS:
            if col in chunk.columns:
                chunk[col] = pd.to_datetime(chunk[col], errors="coerce")

        for col in NUMERIC_COLS:
            if col in chunk.columns:
                chunk[col] = pd.to_numeric(chunk[col], errors="coerce").astype("float32")

        chunks.append(chunk)

    if not chunks:
        raise ValueError("The TSV file appears to be empty or unreadable.")

    df = pd.concat(chunks, ignore_index=True)

    if "PERIOD_BEGIN" in df.columns:
        df = (
            df.sort_values("PERIOD_BEGIN")
              .groupby(
                  ["CITY", "STATE_CODE", "PROPERTY_TYPE"],
                  observed=True,
                  sort=False,
              )
              .last()
              .reset_index()
        )

    for col in CATEGORY_COLS:
        if col in df.columns:
            df[col] = df[col].astype(str).str.strip().astype("category")

    return df


def get_filter_options(df: pd.DataFrame) -> dict:
    states = (
        sorted(df["STATE"].dropna().astype(str).unique().tolist())
        if "STATE" in df.columns else []
    )
    prop_types = (
        sorted(df["PROPERTY_TYPE"].dropna().astype(str).unique().tolist())
        if "PROPERTY_TYPE" in df.columns else []
    )
    return {"states": states, "property_types": prop_types}


def apply_filters(
    df: pd.DataFrame,
    selected_state: str,
    selected_property_type: str,
) -> pd.DataFrame:
    mask = pd.Series(True, index=df.index)

    if selected_state != "All" and "STATE" in df.columns:
        mask &= df["STATE"].astype(str) == selected_state

    if selected_property_type != "All" and "PROPERTY_TYPE" in df.columns:
        mask &= df["PROPERTY_TYPE"].astype(str) == selected_property_type

    return df[mask].copy()