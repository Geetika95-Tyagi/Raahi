from functools import wraps

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import func

from ..models import Booking, Feedback, Rating, User, db
from ..services import catalog

bp = Blueprint("admin", __name__, url_prefix="/admin")
FEEDBACK_STATUSES = ["New", "In Review", "Resolved"]
BOOKING_STATUSES = ["Requested", "Confirmed", "Cancelled"]


def admin_required(view):
    @wraps(view)
    @login_required
    def wrapper(*args, **kwargs):
        if current_user.email.lower() not in current_app.config["ADMIN_EMAILS"]:
            abort(404)
        return view(*args, **kwargs)
    return wrapper


@bp.get("/")
@admin_required
def dashboard():
    cat = catalog()
    top = (db.session.query(Rating.destination_id, func.count(Rating.id), func.avg(Rating.rating))
           .group_by(Rating.destination_id).order_by(func.count(Rating.id).desc()).limit(8).all())
    top = [(cat.destination(d), c, round(a, 1)) for d, c, a in top if cat.destination(d)]
    stats = {
        "users": User.query.filter_by(is_seed=False).count(),
        "ratings": Rating.query.count(),
        "feedback_open": Feedback.query.filter(Feedback.status != "Resolved").count(),
        "bookings": Booking.query.count(),
    }
    feedback = Feedback.query.order_by(Feedback.created_at.desc()).limit(50).all()
    bookings = [(b, cat.package(b.package_id)) for b in Booking.query.order_by(Booking.created_at.desc()).limit(50)]
    return render_template("admin.html", stats=stats, top=top, feedback=feedback, bookings=bookings,
                           FEEDBACK_STATUSES=FEEDBACK_STATUSES, BOOKING_STATUSES=BOOKING_STATUSES)


@bp.post("/feedback/<int:fid>")
@admin_required
def update_feedback(fid):
    fb = db.get_or_404(Feedback, fid)
    status = request.form.get("status")
    if status in FEEDBACK_STATUSES:
        fb.status = status
        db.session.commit()
        flash("Feedback status updated.", "success")
    return redirect(url_for("admin.dashboard"))


@bp.post("/booking/<int:bid>")
@admin_required
def update_booking(bid):
    b = db.get_or_404(Booking, bid)
    status = request.form.get("status")
    if status in BOOKING_STATUSES:
        b.status = status
        db.session.commit()
        flash("Booking status updated.", "success")
    return redirect(url_for("admin.dashboard"))
