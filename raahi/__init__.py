from flask import Flask, render_template
from flask_login import LoginManager, current_user

from .catalog import CATEGORY_META, MONTHS, Catalog
from .config import Config
from .models import User, db
from .recommender import Recommender
from .seed import seed_database
from .services import csrf_token, verify_csrf

login_manager = LoginManager()
login_manager.login_view = "auth.login"
login_manager.login_message = "Please log in to continue your journey."
login_manager.login_message_category = "info"


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    db.init_app(app)
    login_manager.init_app(app)

    catalog = Catalog(app.config["DATA_DIR"])
    app.extensions["raahi_catalog"] = catalog
    app.extensions["raahi_recommender"] = Recommender(catalog.destinations)
    app.extensions["raahi_state"] = {"dirty": True}

    with app.app_context():
        db.create_all()
        seed_database(catalog)

    from .routes.admin import bp as admin_bp
    from .routes.api import bp as api_bp
    from .routes.auth import bp as auth_bp
    from .routes.main import bp as main_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(api_bp)
    app.register_blueprint(admin_bp)

    app.before_request(verify_csrf)

    @app.context_processor
    def inject_globals():
        is_admin = current_user.is_authenticated and current_user.email.lower() in app.config["ADMIN_EMAILS"]
        return {
            "csrf_token": csrf_token,
            "CATEGORY_META": CATEGORY_META,
            "MONTHS": MONTHS,
            "is_admin": is_admin,
        }

    @app.template_filter("inr")
    def inr(value):
        try:
            value = int(value)
        except (TypeError, ValueError):
            return value
        s = str(value)
        if len(s) <= 3:
            return f"₹{s}"
        head, tail = s[:-3], s[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        return "₹" + ",".join(parts) + "," + tail

    @app.errorhandler(404)
    def not_found(e):
        return render_template("error.html", code=404, message="This road leads nowhere… yet."), 404

    @app.errorhandler(400)
    def bad_request(e):
        return render_template("error.html", code=400, message=getattr(e, "description", "Bad request")), 400

    @app.get("/healthz")
    def healthz():
        return {"status": "ok"}

    return app
