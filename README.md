# AI Housing Market Insights Platform

A production-structured AI-powered housing data analysis platform built with
**Python**, **Streamlit**, and **Google Gemini AI**.

---

## Quick Start

### 1 — Install dependencies
```bash
pip install -r requirements.txt
```

### 2 — Place your TSV file
Copy `city_market_tracker.tsv` into the same folder as `app.py`,
**or** enter the full path in the sidebar **Data File** input at runtime.

### 3 — Run the app
```bash
streamlit run app.py
```

The app opens at `http://localhost:8501`.

### 4 — Configure Gemini
1. Get a free key at <https://makersuite.google.com/app/apikey>
2. Paste it into **API Configuration** in the sidebar and press Enter.

---

## Features

| Tab | What it shows |
|-----|---------------|
| Visualizations | Price trends, state bar chart, property-type donut, days-on-market |
| AI Chat | Natural-language Q&A powered by Gemini 1.5 Flash |
| Data Table | Sortable table of top-200 records + CSV export |
| Advanced Analytics | YoY distribution, price vs inventory scatter, top performers |

### Sidebar filters
- **State** — filter to any US state
- **Property Type** — Single Family, Condo, Townhouse, etc.
- **Quick Filters** — one-click buttons for common property types
- **TSV path** — change the data file without restarting

---

## Expected TSV Columns

| Column | Type | Description |
|--------|------|-------------|
| `PERIOD_BEGIN` | date | Start of reporting period |
| `PERIOD_END` | date | End of reporting period |
| `CITY` | string | City name |
| `STATE` | string | Full state name |
| `STATE_CODE` | string | Two-letter code |
| `PROPERTY_TYPE` | string | e.g. Single Family Residential |
| `MEDIAN_SALE_PRICE` | float | Median sale price |
| `MEDIAN_LIST_PRICE` | float | Median list price |
| `MEDIAN_SALE_PRICE_YOY` | float | YoY change (decimal, e.g. 0.05) |
| `HOMES_SOLD` | int | Number of homes sold |
| `INVENTORY` | int | Active listings |
| `MEDIAN_DOM` | float | Median days on market |

Extra columns are ignored automatically.

---

## Example AI Chat Questions

- *"What are the cheapest cities in California?"*
- *"Which markets have the highest YoY growth?"*
- *"Compare condo prices across Texas cities"*
- *"Show me markets with declining inventory"*

---

## Tech Stack

- **Streamlit** — interactive web UI
- **Pandas** — data loading & processing
- **Plotly** — interactive charts
- **Google Gemini 1.5 Flash** — AI analysis

---

*Data sourced from Redfin city market tracker.*
