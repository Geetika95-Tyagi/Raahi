"""Glue between the database and the recommender (keeps CF model in sync with new ratings)."""
import secrets
import threading

import pandas as pd
from flask import abort, current_app, request, session

from .models import Rating, Wishlist, db

_lock = threading.Lock()


def catalog():
    return current_app.extensions["raahi_catalog"]


def recommender():
    rec = current_app.extensions["raahi_recommender"]
    state = current_app.extensions["raahi_state"]
    if state["dirty"]:
        with _lock:
            if state["dirty"]:
                rows = db.session.query(Rating.user_id, Rating.destination_id, Rating.rating).all()
                rec.fit_collaborative(pd.DataFrame(rows, columns=["user_id", "destination_id", "rating"]))
                state["dirty"] = False
    return rec


def mark_ratings_changed():
    current_app.extensions["raahi_state"]["dirty"] = True


def user_ratings(user_id) -> dict[int, int]:
    return {r.destination_id: r.rating for r in Rating.query.filter_by(user_id=user_id).all()}


def wishlist_ids(user_id) -> set[int]:
    return {w.destination_id for w in Wishlist.query.filter_by(user_id=user_id).all()}


def community_stats(dest_id: int):
    rows = Rating.query.filter_by(destination_id=dest_id).all()
    if not rows:
        return {"count": 0, "avg": None}
    return {"count": len(rows), "avg": round(sum(r.rating for r in rows) / len(rows), 1)}


# --- minimal CSRF protection --------------------------------------------------
def csrf_token():
    if "_csrf" not in session:
        session["_csrf"] = secrets.token_urlsafe(32)
    return session["_csrf"]


def verify_csrf():
    if request.method in ("POST", "PUT", "DELETE"):
        sent = request.form.get("_csrf") or request.headers.get("X-CSRF-Token")
        if not sent or not secrets.compare_digest(sent, session.get("_csrf", "")):
            abort(400, description="Invalid or missing CSRF token. Please refresh and try again.")
