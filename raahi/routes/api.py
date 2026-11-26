"""JSON API used by the front-end for dynamic browsing (and usable on its own)."""
from flask import Blueprint, jsonify, request
from flask_login import current_user

from ..catalog import CATEGORY_META
from ..services import catalog, recommender, user_ratings

bp = Blueprint("api", __name__, url_prefix="/api")

DEST_FIELDS = ["id", "name", "city", "state", "category", "tags", "best_season", "ideal_days",
               "avg_cost_per_day", "rating", "description", "icon", "color", "scene", "latitude", "longitude"]
PKG_FIELDS = ["id", "title", "destination_ids", "duration_days", "price", "price_per_day", "theme",
              "group_size", "includes", "highlights", "icon", "color", "scene"]


def _dest(d):
    return {k: d[k] for k in DEST_FIELDS}


@bp.get("/destinations")
def destinations():
    a = request.args
    df = catalog().search_destinations(
        q=a.get("q", "").strip(), category=a.get("category", ""), state=a.get("state", ""),
        max_budget=a.get("budget", type=int), month=a.get("month", type=int), sort=a.get("sort", "rating"),
    )
    return jsonify({"count": len(df), "results": [_dest(d) for d in df.to_dict("records")]})


@bp.get("/packages")
def packages():
    a = request.args
    cat = catalog()
    df = cat.search_packages(theme=a.get("theme", ""), max_price=a.get("max_price", type=int),
                             max_days=a.get("max_days", type=int), dest_id=a.get("destination", type=int),
                             sort=a.get("sort", "price"))
    out = []
    for p in df.to_dict("records"):
        item = {k: p[k] for k in PKG_FIELDS}
        item["places"] = [cat.destination(i)["name"] for i in p["destination_ids"] if cat.destination(i)]
        out.append(item)
    return jsonify({"count": len(out), "results": out})


@bp.get("/recommend")
def recommend():
    """Quick planner: interests + budget + month (works for guests; personalised when logged in)."""
    a = request.args
    interests = [i for i in a.get("interests", "").split(",") if i in CATEGORY_META]
    ratings = user_ratings(current_user.id) if current_user.is_authenticated else {}
    if current_user.is_authenticated and not interests:
        interests = current_user.interest_list
    recs = recommender().recommend(ratings, interests, a.get("budget", type=int), a.get("month", type=int),
                                   n=min(a.get("n", 8, type=int), 24))
    cat = catalog()
    return jsonify({"results": [
        {**_dest(cat.destination(r.destination_id)), "score": round(r.score, 3), "reason": r.reason}
        for r in recs
    ]})


@bp.get("/similar/<int:dest_id>")
def similar(dest_id):
    cat = catalog()
    return jsonify({"results": [{**_dest(cat.destination(d)), "similarity": round(s, 3)}
                                for d, s in recommender().similar_destinations(dest_id, 6)]})
