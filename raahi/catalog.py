"""Loads and cleans the destination / package datasets with pandas."""
from pathlib import Path

import pandas as pd

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

CATEGORY_META = {
    "Heritage": {"scene": "heritage", "icon": "🏰", "color": "#ff6b35"},
    "Beach": {"scene": "beach", "icon": "🏖️", "color": "#00b4d8"},
    "Hill Station": {"scene": "hill", "icon": "🏔️", "color": "#7b2ff7"},
    "Spiritual": {"scene": "spiritual", "icon": "🛕", "color": "#ffb703"},
    "Wildlife": {"scene": "wildlife", "icon": "🐅", "color": "#2dc653"},
    "Adventure": {"scene": "adventure", "icon": "🪂", "color": "#f72585"},
    "Nature": {"scene": "nature", "icon": "🌿", "color": "#06d6a0"},
    "City": {"scene": "city", "icon": "🌆", "color": "#4361ee"},
}


def season_months(season: str) -> list[int]:
    """'Oct-Mar' -> [10, 11, 12, 1, 2, 3] (1-based month numbers, wraps around year end)."""
    try:
        start, end = (MONTHS.index(p.strip()[:3].title()) for p in season.split("-"))
    except (ValueError, AttributeError):
        return list(range(1, 13))
    months, m = [], start
    while True:
        months.append(m + 1)
        if m == end:
            return months
        m = (m + 1) % 12


class Catalog:
    def __init__(self, data_dir: Path):
        self.destinations = self._load_destinations(data_dir / "destinations.csv")
        self.packages = self._load_packages(data_dir / "packages.csv")
        self._dest_by_id = {int(r["id"]): r for r in self.destinations.to_dict("records")}
        self._pkg_by_id = {int(r["id"]): r for r in self.packages.to_dict("records")}

    @staticmethod
    def _load_destinations(path: Path) -> pd.DataFrame:
        df = pd.read_csv(path)
        df = df.drop_duplicates(subset="id").dropna(subset=["name", "category"])
        df["tags"] = df["tags"].fillna("").str.lower().str.strip()
        df["description"] = df["description"].fillna("").str.strip()
        df["avg_cost_per_day"] = pd.to_numeric(df["avg_cost_per_day"], errors="coerce").fillna(3000).astype(int)
        df["rating"] = pd.to_numeric(df["rating"], errors="coerce").fillna(4.0)
        df["months"] = df["best_season"].apply(season_months)
        df["icon"] = df["category"].map(lambda c: CATEGORY_META.get(c, {}).get("icon", "📍"))
        df["color"] = df["category"].map(lambda c: CATEGORY_META.get(c, {}).get("color", "#ff006e"))
        df["scene"] = df["category"].map(lambda c: CATEGORY_META.get(c, {}).get("scene", "nature"))
        return df.reset_index(drop=True)

    def _load_packages(self, path: Path) -> pd.DataFrame:
        df = pd.read_csv(path)
        df["destination_ids"] = df["destination_ids"].astype(str).apply(lambda s: [int(x) for x in s.split("|")])
        df["includes"] = df["includes"].fillna("").apply(lambda s: [x for x in s.split("|") if x])
        df["icon"] = df["theme"].map(lambda c: CATEGORY_META.get(c, {}).get("icon", "🧳"))
        df["color"] = df["theme"].map(lambda c: CATEGORY_META.get(c, {}).get("color", "#ff006e"))
        df["scene"] = df["theme"].map(lambda c: CATEGORY_META.get(c, {}).get("scene", "nature"))
        df["price_per_day"] = (df["price"] / df["duration_days"]).round().astype(int)
        return df

    # --- lookups -----------------------------------------------------------
    def destination(self, dest_id: int):
        return self._dest_by_id.get(int(dest_id))

    def package(self, pkg_id: int):
        pkg = self._pkg_by_id.get(int(pkg_id))
        if pkg is None:
            return None
        pkg = dict(pkg)
        pkg["destinations"] = [self.destination(d) for d in pkg["destination_ids"] if self.destination(d)]
        return pkg

    @property
    def categories(self):
        return list(CATEGORY_META.keys())

    @property
    def states(self):
        return sorted(self.destinations["state"].unique().tolist())

    def search_destinations(self, q="", category="", state="", max_budget=None, month=None, sort="rating"):
        df = self.destinations
        if q:
            ql = q.lower()
            mask = (
                df["name"].str.lower().str.contains(ql, regex=False)
                | df["city"].str.lower().str.contains(ql, regex=False)
                | df["state"].str.lower().str.contains(ql, regex=False)
                | df["tags"].str.contains(ql, regex=False)
            )
            df = df[mask]
        if category:
            df = df[df["category"] == category]
        if state:
            df = df[df["state"] == state]
        if max_budget:
            df = df[df["avg_cost_per_day"] <= int(max_budget)]
        if month:
            df = df[df["months"].apply(lambda ms: int(month) in ms)]
        if sort == "budget":
            df = df.sort_values("avg_cost_per_day")
        elif sort == "name":
            df = df.sort_values("name")
        else:
            df = df.sort_values("rating", ascending=False)
        return df

    def search_packages(self, theme="", max_price=None, max_days=None, dest_id=None, sort="price"):
        df = self.packages
        if theme:
            df = df[df["theme"] == theme]
        if max_price:
            df = df[df["price"] <= int(max_price)]
        if max_days:
            df = df[df["duration_days"] <= int(max_days)]
        if dest_id:
            df = df[df["destination_ids"].apply(lambda ids: int(dest_id) in ids)]
        if sort == "duration":
            df = df.sort_values("duration_days")
        elif sort == "price_desc":
            df = df.sort_values("price", ascending=False)
        else:
            df = df.sort_values("price")
        return df
