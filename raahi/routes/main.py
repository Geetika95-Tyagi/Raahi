from datetime import date, datetime, timezone

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from ..catalog import CATEGORY_META
from ..models import Booking, Feedback, Rating, Wishlist, db
from ..services import (catalog, community_stats, mark_ratings_changed, recommender, user_ratings,
                        wishlist_ids)

bp = Blueprint("main", __name__)


@bp.get("/")
def index():
    cat = catalog()
    top = cat.destinations.sort_values("rating", ascending=False).head(8).to_dict("records")
    counts = cat.destinations["category"].value_counts().to_dict()
    packages = cat.packages.sort_values("price").head(3).to_dict("records")
    stats = {
        "destinations": len(cat.destinations),
        "states": cat.destinations["state"].nunique(),
        "packages": len(cat.packages),
        "ratings": Rating.query.count(),
    }
    return render_template("index.html", top=top, counts=counts, packages=packages, stats=stats)


@bp.get("/explore")
def explore():
    cat = catalog()
    return render_template("explore.html", categories=cat.categories, states=cat.states,
                           initial=request.args.to_dict())


@bp.get("/destination/<int:dest_id>")
def destination(dest_id):
    cat = catalog()
    dest = cat.destination(dest_id)
    if dest is None:
        abort(404)
    rec = recommender()
    my_tags = set(dest["tags"].split())
    similar = []
    for d, _ in rec.similar_destinations(dest_id, 6):
        other = cat.destination(d)
        shared = [t for t in other["tags"].split() if t in my_tags][:3]
        why = ("Also " + ", ".join(t.replace("-", " ") for t in shared)) if shared else f"Similar {other['category'].lower()} vibe"
        similar.append((other, why))
    reviews = (Rating.query.filter(Rating.destination_id == dest_id, Rating.review != "")
               .order_by(Rating.created_at.desc()).limit(10).all())
    my_rating, in_wishlist = None, False
    if current_user.is_authenticated:
        my_rating = Rating.query.filter_by(user_id=current_user.id, destination_id=dest_id).first()
        in_wishlist = dest_id in wishlist_ids(current_user.id)
    packages = cat.search_packages(dest_id=dest_id).to_dict("records")
    return render_template("destination.html", d=dest, similar=similar, reviews=reviews,
                           my_rating=my_rating, in_wishlist=in_wishlist, packages=packages,
                           stats=community_stats(dest_id))


@bp.post("/destination/<int:dest_id>/rate")
@login_required
def rate(dest_id):
    if catalog().destination(dest_id) is None:
        abort(404)
    value = request.form.get("rating", type=int)
    if not value or not 1 <= value <= 5:
        flash("Please choose a rating between 1 and 5 stars.", "error")
        return redirect(url_for("main.destination", dest_id=dest_id))
    review = (request.form.get("review") or "").strip()[:1000]
    r = Rating.query.filter_by(user_id=current_user.id, destination_id=dest_id).first()
    if r:
        r.rating, r.review, r.created_at = value, review, datetime.now(timezone.utc)
    else:
        db.session.add(Rating(user_id=current_user.id, destination_id=dest_id, rating=value, review=review))
    db.session.commit()
    mark_ratings_changed()
    flash("Thanks! Your rating will sharpen your recommendations.", "success")
    return redirect(url_for("main.destination", dest_id=dest_id))


@bp.post("/destination/<int:dest_id>/wishlist")
@login_required
def toggle_wishlist(dest_id):
    if catalog().destination(dest_id) is None:
        abort(404)
    w = Wishlist.query.filter_by(user_id=current_user.id, destination_id=dest_id).first()
    if w:
        db.session.delete(w)
        flash("Removed from your wishlist.", "info")
    else:
        db.session.add(Wishlist(user_id=current_user.id, destination_id=dest_id))
        flash("Added to your wishlist ❤️", "success")
    db.session.commit()
    return redirect(request.referrer or url_for("main.destination", dest_id=dest_id))


@bp.get("/for-you")
@login_required
def recommendations():
    cat = catalog()
    ratings = user_ratings(current_user.id)
    month = request.args.get("month", type=int)
    recs = recommender().recommend(ratings, current_user.interest_list, current_user.budget, month=month, n=12)
    items = [{"d": cat.destination(r.destination_id), "r": r, "match": max(0.0, min(1.0, r.score))}
             for r in recs]
    return render_template("recommendations.html", items=items, n_ratings=len(ratings), month=month)


@bp.get("/packages")
def packages():
    cat = catalog()
    return render_template("packages.html", themes=sorted(cat.packages["theme"].unique()),
                           initial=request.args.to_dict())


@bp.route("/package/<int:pkg_id>", methods=["GET", "POST"])
def package(pkg_id):
    pkg = catalog().package(pkg_id)
    if pkg is None:
        abort(404)
    if request.method == "POST":
        if not current_user.is_authenticated:
            flash("Log in to request a booking.", "info")
            return redirect(url_for("auth.login", next=request.path))
        try:
            travel_date = date.fromisoformat(request.form.get("travel_date", ""))
        except ValueError:
            travel_date = None
        travellers = request.form.get("travellers", type=int) or 0
        if not travel_date or travel_date <= date.today():
            flash("Please pick a future travel date.", "error")
        elif not 1 <= travellers <= 20:
            flash("Number of travellers must be between 1 and 20.", "error")
        else:
            db.session.add(Booking(user_id=current_user.id, package_id=pkg_id, travel_date=travel_date,
                                   travellers=travellers, notes=(request.form.get("notes") or "")[:1000]))
            db.session.commit()
            flash("Booking request sent! Track it from your profile.", "success")
            return redirect(url_for("main.profile"))
    return render_template("package.html", p=pkg, today=date.today().isoformat())


@bp.route("/feedback", methods=["GET", "POST"])
def feedback():
    if request.method == "POST":
        name = (request.form.get("name") or "").strip()
        email = (request.form.get("email") or "").strip()
        message = (request.form.get("message") or "").strip()
        category = request.form.get("category") or "General"
        if not name or "@" not in email or len(message) < 5:
            flash("Please fill in your name, a valid email and a message.", "error")
        else:
            db.session.add(Feedback(user_id=current_user.id if current_user.is_authenticated else None,
                                    name=name[:80], email=email[:120], category=category[:40],
                                    message=message[:3000]))
            db.session.commit()
            flash("Thank you for your feedback! Our team will look into it.", "success")
            return redirect(url_for("main.feedback"))
    mine = []
    if current_user.is_authenticated:
        mine = Feedback.query.filter_by(user_id=current_user.id).order_by(Feedback.created_at.desc()).all()
    return render_template("feedback.html", mine=mine)


@bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    cat = catalog()
    if request.method == "POST":
        current_user.name = (request.form.get("name") or current_user.name).strip()[:80]
        current_user.interests = ",".join(i for i in request.form.getlist("interests") if i in CATEGORY_META)
        current_user.budget = max(500, min(request.form.get("budget", type=int) or 4000, 50000))
        db.session.commit()
        flash("Profile updated — your recommendations have been refreshed.", "success")
        return redirect(url_for("main.profile"))
    ratings = Rating.query.filter_by(user_id=current_user.id).order_by(Rating.created_at.desc()).all()
    rated = [(cat.destination(r.destination_id), r) for r in ratings if cat.destination(r.destination_id)]
    wish = [cat.destination(d) for d in wishlist_ids(current_user.id) if cat.destination(d)]
    bookings = [(b, cat.package(b.package_id)) for b in
                Booking.query.filter_by(user_id=current_user.id).order_by(Booking.created_at.desc()).all()]
    return render_template("profile.html", rated=rated, wish=wish, bookings=bookings)
