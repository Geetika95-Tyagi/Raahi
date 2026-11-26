"""Data-collection pipeline for Raahi.

Scrapes public tourism tables (Wikipedia lists of UNESCO sites / hill stations /
national parks in India) with requests + pandas, cleans them, and writes CSVs to
scraper/output/ so they can be reviewed and merged into data/destinations.csv.

Usage:
    pip install -r requirements-dev.txt
    python scraper/scrape_destinations.py
"""
from __future__ import annotations

import io
import re
import sys
import time
from pathlib import Path

import pandas as pd
import requests

OUT = Path(__file__).parent / "output"
HEADERS = {"User-Agent": "RaahiDataCollector/1.0 (educational project)"}

SOURCES = {
    "heritage": ("https://en.wikipedia.org/wiki/List_of_World_Heritage_Sites_in_India", "Heritage"),
    "hill_stations": ("https://en.wikipedia.org/wiki/List_of_hill_stations_in_India", "Hill Station"),
    "national_parks": ("https://en.wikipedia.org/wiki/List_of_national_parks_of_India", "Wildlife"),
}


def fetch_tables(url: str) -> list[pd.DataFrame]:
    resp = requests.get(url, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    return pd.read_html(io.StringIO(resp.text))


def clean_text(s) -> str:
    s = re.sub(r"\[[^\]]*\]", "", str(s))  # strip footnote markers like [12]
    return re.sub(r"\s+", " ", s).strip()


def pick_column(df: pd.DataFrame, *candidates) -> str | None:
    for col in df.columns:
        name = " ".join(map(str, col)) if isinstance(col, tuple) else str(col)
        if any(c.lower() in name.lower() for c in candidates):
            return col
    return None


def normalise(tables: list[pd.DataFrame], category: str) -> pd.DataFrame:
    rows = []
    for t in tables:
        name_col = pick_column(t, "name", "site", "hill station", "park")
        state_col = pick_column(t, "state", "location", "region")
        if name_col is None or state_col is None or len(t) < 3:
            continue
        for _, r in t.iterrows():
            name, state = clean_text(r[name_col]), clean_text(r[state_col])
            if name and name.lower() != "nan" and len(name) < 120:
                rows.append({"name": name, "state": state, "category": category})
    df = pd.DataFrame(rows).drop_duplicates(subset=["name"])
    return df


def main() -> int:
    OUT.mkdir(exist_ok=True)
    frames = []
    for key, (url, category) in SOURCES.items():
        try:
            df = normalise(fetch_tables(url), category)
            df.to_csv(OUT / f"{key}.csv", index=False)
            frames.append(df)
            print(f"[ok] {key}: {len(df)} rows")
        except Exception as exc:  # network errors, layout changes
            print(f"[skip] {key}: {exc}", file=sys.stderr)
        time.sleep(1)  # be polite
    if not frames:
        return 1
    combined = pd.concat(frames, ignore_index=True)
    existing = pd.read_csv(Path(__file__).parent.parent / "data" / "destinations.csv")
    new = combined[~combined["name"].str.lower().isin(existing["name"].str.lower())]
    new.to_csv(OUT / "candidates_not_in_catalog.csv", index=False)
    print(f"{len(combined)} scraped, {len(new)} new candidates -> {OUT / 'candidates_not_in_catalog.csv'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
