# Entry point alias so both `gunicorn app:app` and `gunicorn wsgi:app` work.
from wsgi import app  # noqa: F401
