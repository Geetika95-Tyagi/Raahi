import os
import secrets
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _database_url() -> str:
    url = os.environ.get("DATABASE_URL")
    if not url:
        (BASE_DIR / "instance").mkdir(exist_ok=True)
        return f"sqlite:///{BASE_DIR / 'instance' / 'raahi.db'}"
    # Render/Heroku style URLs use the legacy "postgres://" scheme.
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql+psycopg://", 1)
    elif url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+psycopg://", 1)
    return url


ON_RENDER = os.environ.get("RENDER") == "true"  # Render sets this automatically
PRODUCTION = ON_RENDER or os.environ.get("FLASK_ENV") == "production"


class Config:
    # Never fall back to a guessable key in production: use a random per-process key
    # (logins reset on restart, which is fine for a single-worker demo deployment).
    SECRET_KEY = os.environ.get("SECRET_KEY") or (secrets.token_hex(32) if PRODUCTION else "dev-only-change-me")
    SQLALCHEMY_DATABASE_URI = _database_url()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}
    DATA_DIR = BASE_DIR / "data"
    # Comma separated list of emails that get access to the admin dashboard.
    ADMIN_EMAILS = [
        e.strip().lower() for e in os.environ.get("ADMIN_EMAILS", "").split(",") if e.strip()
    ]
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = PRODUCTION


class TestConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SECRET_KEY = "test"
    SESSION_COOKIE_SECURE = False
