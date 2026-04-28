"""
WSGI entry point for production servers (gunicorn, uwsgi).

Usage:
    gunicorn --bind 127.0.0.1:4222 --workers 2 --threads 4 --chdir backend wsgi:app
"""

from app import app  # noqa: F401  (re-export for WSGI servers)
