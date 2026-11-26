from datetime import datetime, timezone

from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash

db = SQLAlchemy()


def utcnow():
    return datetime.now(timezone.utc)


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    interests = db.Column(db.String(255), default="")  # comma separated categories
    budget = db.Column(db.Integer, default=4000)  # INR per day
    is_seed = db.Column(db.Boolean, default=False)  # synthetic users used to bootstrap CF
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow)

    ratings = db.relationship("Rating", backref="user", lazy=True, cascade="all, delete-orphan")
    wishlist = db.relationship("Wishlist", backref="user", lazy=True, cascade="all, delete-orphan")

    def set_password(self, password: str):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    @property
    def interest_list(self):
        return [i for i in (self.interests or "").split(",") if i]


class Rating(db.Model):
    """A user's rating + optional review of a destination (the feedback that drives CF)."""

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    destination_id = db.Column(db.Integer, nullable=False, index=True)
    rating = db.Column(db.Integer, nullable=False)
    review = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow)
    __table_args__ = (db.UniqueConstraint("user_id", "destination_id", name="uq_user_dest"),)


class Wishlist(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    destination_id = db.Column(db.Integer, nullable=False)
    __table_args__ = (db.UniqueConstraint("user_id", "destination_id", name="uq_user_wish"),)


class Feedback(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)
    name = db.Column(db.String(80), nullable=False)
    email = db.Column(db.String(120), nullable=False)
    category = db.Column(db.String(40), default="General")
    message = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(20), default="New")  # New / In Review / Resolved
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow)


class Booking(db.Model):
    """Tour package enquiry / booking request."""

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    package_id = db.Column(db.Integer, nullable=False)
    travel_date = db.Column(db.Date, nullable=False)
    travellers = db.Column(db.Integer, default=1)
    notes = db.Column(db.Text, default="")
    status = db.Column(db.String(20), default="Requested")
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow)

    user = db.relationship("User", backref="bookings")
