"""Hybrid recommendation engine for Raahi.

* Content-based filtering: TF-IDF over category, tags, state and description, then
  cosine similarity between destinations and between a user's taste profile and
  every destination.
* Collaborative filtering: item-item collaborative filtering on the mean-centred
  user x destination rating matrix (cosine similarity between item columns).
* Hybrid: a weighted blend whose collaborative weight grows with the number of
  ratings a user has given (so new users rely on content + their stated interests).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


@dataclass
class Recommendation:
    destination_id: int
    score: float
    reason: str
    content_score: float
    collab_score: float


def _minmax(x: np.ndarray) -> np.ndarray:
    lo, hi = np.nanmin(x), np.nanmax(x)
    if hi - lo < 1e-9:
        return np.zeros_like(x)
    return (x - lo) / (hi - lo)


class Recommender:
    def __init__(self, destinations: pd.DataFrame):
        self.df = destinations.reset_index(drop=True)
        self.ids = self.df["id"].astype(int).to_numpy()
        self.idx = {int(d): i for i, d in enumerate(self.ids)}

        corpus = (
            (self.df["category"].str.lower() + " ") * 3
            + self.df["tags"].str.replace("-", "_") + " "
            + self.df["tags"].str.replace("-", "_") + " "
            + self.df["state"].str.lower().str.replace(" ", "_") + " "
            + self.df["description"].str.lower()
        )
        self.vectorizer = TfidfVectorizer(stop_words="english", sublinear_tf=True, ngram_range=(1, 2), min_df=1)
        self.item_matrix = self.vectorizer.fit_transform(corpus)
        self.content_sim = cosine_similarity(self.item_matrix)
        np.fill_diagonal(self.content_sim, 0.0)

        self.popularity = _minmax(self.df["rating"].to_numpy(dtype=float))
        self.item_sim_cf: np.ndarray | None = None
        self.user_rows: dict[int, np.ndarray] = {}
        self.user_means: dict[int, float] = {}

    # ------------------------------------------------------------------ content
    def similar_destinations(self, dest_id: int, n: int = 6) -> list[tuple[int, float]]:
        i = self.idx.get(int(dest_id))
        if i is None:
            return []
        order = np.argsort(-self.content_sim[i])[:n]
        return [(int(self.ids[j]), float(self.content_sim[i, j])) for j in order]

    def content_scores(self, ratings: dict[int, int], interests: list[str]) -> np.ndarray:
        """Cosine similarity between a user taste vector and each destination."""
        profile = None
        for dest_id, r in ratings.items():
            i = self.idx.get(int(dest_id))
            if i is None:
                continue
            w = (r - 2.5)  # 1-2 stars push away, 4-5 stars pull towards
            vec = self.item_matrix[i] * w
            profile = vec if profile is None else profile + vec
        if interests:
            text = " ".join((i.lower() + " ") * 3 for i in interests)
            ivec = self.vectorizer.transform([text]) * 2.0
            profile = ivec if profile is None else profile + ivec
        if profile is None:
            return np.zeros(len(self.ids))
        return cosine_similarity(profile, self.item_matrix).ravel()

    # ------------------------------------------------------------ collaborative
    def fit_collaborative(self, ratings: pd.DataFrame):
        """ratings: DataFrame with columns user_id, destination_id, rating."""
        self.user_rows, self.user_means = {}, {}
        if ratings.empty:
            self.item_sim_cf = None
            return
        ratings = ratings[ratings["destination_id"].isin(self.idx.keys())]
        users = ratings["user_id"].unique()
        uidx = {u: k for k, u in enumerate(users)}
        R = np.zeros((len(users), len(self.ids)))
        M = np.zeros_like(R)
        for u, d, r in ratings[["user_id", "destination_id", "rating"]].itertuples(index=False):
            R[uidx[u], self.idx[int(d)]] = r
            M[uidx[u], self.idx[int(d)]] = 1
        counts = M.sum(axis=1)
        means = np.divide(R.sum(axis=1), counts, out=np.zeros_like(counts), where=counts > 0)
        centred = (R - means[:, None]) * M
        self.item_sim_cf = cosine_similarity(centred.T)
        np.fill_diagonal(self.item_sim_cf, 0.0)
        for u, k in uidx.items():
            self.user_rows[int(u)] = centred[k]
            self.user_means[int(u)] = float(means[k])

    def collab_scores(self, ratings: dict[int, int]) -> np.ndarray | None:
        """Predicted (centred) preference for every item from the user's own ratings."""
        if self.item_sim_cf is None or not ratings:
            return None
        mean = np.mean(list(ratings.values()))
        r = np.zeros(len(self.ids))
        mask = np.zeros(len(self.ids))
        for d, v in ratings.items():
            i = self.idx.get(int(d))
            if i is not None:
                r[i] = v - mean
                mask[i] = 1
        sim = self.item_sim_cf
        num = sim @ r
        den = np.abs(sim) @ mask + 1e-6
        return num / den

    # ------------------------------------------------------------------ hybrid
    def recommend(
        self,
        ratings: dict[int, int],
        interests: list[str] | None = None,
        budget: int | None = None,
        month: int | None = None,
        n: int = 12,
        exclude: set[int] | None = None,
        diversity: float = 0.1,
    ) -> list[Recommendation]:
        interests = interests or []
        exclude = set(exclude or set()) | set(int(k) for k in ratings)

        content = self.content_scores(ratings, interests)
        collab = self.collab_scores(ratings)
        content_n = _minmax(content)
        collab_n = _minmax(collab) if collab is not None else np.zeros_like(content_n)

        n_ratings = len(ratings)
        w_collab = min(0.55, 0.08 * n_ratings) if collab is not None else 0.0
        w_pop = 0.15 if n_ratings < 3 else 0.08
        w_content = 1.0 - w_collab - w_pop
        if not interests and not ratings:
            w_content, w_pop = 0.0, 1.0

        score = w_content * content_n + w_collab * collab_n + w_pop * self.popularity

        costs = self.df["avg_cost_per_day"].to_numpy()
        if budget:
            over = np.clip((costs - budget) / max(budget, 1), 0, None)
            score = score - 0.5 * over
        if month:
            in_season = self.df["months"].apply(lambda ms: int(month) in ms).to_numpy()
            score = score + np.where(in_season, 0.08, -0.15)

        liked = [d for d, v in ratings.items() if v >= 4 and int(d) in self.idx]
        # Greedy re-rank with a small penalty for repeating a category, so a user who
        # likes beaches *and* mountains sees both instead of 12 hill stations.
        cats = self.df["category"].to_numpy()
        candidates = [j for j in np.argsort(-score) if int(self.ids[j]) not in exclude][: n * 4]
        picked, seen = [], {}
        while candidates and len(picked) < n:
            best = max(candidates, key=lambda j: score[j] - diversity * seen.get(cats[j], 0))
            candidates.remove(best)
            picked.append(best)
            seen[cats[best]] = seen.get(cats[best], 0) + 1
        return [
            Recommendation(int(self.ids[j]), float(score[j]), self._reason(j, liked, interests, collab_n, w_collab),
                           float(content_n[j]), float(collab_n[j]))
            for j in picked
        ]

    def _reason(self, j, liked, interests, collab_n, w_collab) -> str:
        if w_collab > 0.2 and collab_n[j] > 0.75:
            return "Travellers with similar taste loved this"
        if liked:
            best = max(liked, key=lambda d: self.content_sim[self.idx[int(d)], j])
            if self.content_sim[self.idx[int(best)], j] > 0.12:
                return f"Because you liked {self.df.loc[self.idx[int(best)], 'name']}"
        cat = self.df.loc[j, "category"]
        if cat in interests:
            return f"Matches your love for {cat}"
        return "Highly rated by travellers"
