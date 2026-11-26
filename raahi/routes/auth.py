import re
from urllib.parse import urlparse

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user

from ..catalog import CATEGORY_META
from ..models import User, db

bp = Blueprint("auth", __name__)
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _safe_next(target):
    if target and urlparse(target).netloc == "" and target.startswith("/"):
        return target
    return url_for("main.recommendations")


@bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("main.recommendations"))
    form = {"name": "", "email": "", "interests": [], "budget": 4000}
    if request.method == "POST":
        form = {
            "name": request.form.get("name", "").strip(),
            "email": request.form.get("email", "").strip().lower(),
            "interests": [i for i in request.form.getlist("interests") if i in CATEGORY_META],
            "budget": request.form.get("budget", type=int) or 4000,
        }
        password = request.form.get("password", "")
        errors = []
        if len(form["name"]) < 2:
            errors.append("Please enter your name.")
        if not EMAIL_RE.match(form["email"]):
            errors.append("Please enter a valid email address.")
        if len(password) < 6:
            errors.append("Password must be at least 6 characters.")
        if password != request.form.get("confirm", ""):
            errors.append("Passwords do not match.")
        if User.query.filter_by(email=form["email"]).first():
            errors.append("An account with this email already exists.")
        if errors:
            for e in errors:
                flash(e, "error")
        else:
            user = User(name=form["name"], email=form["email"], interests=",".join(form["interests"]),
                        budget=max(500, min(form["budget"], 50000)))
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            login_user(user)
            flash(f"Welcome aboard, {user.name}! Here are picks made just for you.", "success")
            return redirect(url_for("main.recommendations"))
    return render_template("auth/register.html", form=form)


@bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("main.recommendations"))
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        user = User.query.filter_by(email=email, is_seed=False).first()
        if user and user.check_password(request.form.get("password", "")):
            login_user(user, remember=bool(request.form.get("remember")))
            flash(f"Welcome back, {user.name}!", "success")
            return redirect(_safe_next(request.args.get("next")))
        flash("Invalid email or password.", "error")
    return render_template("auth/login.html")


@bp.post("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out. Safe travels!", "info")
    return redirect(url_for("main.index"))
