"""Test fixtures for Presidio Local Anonymizer."""

import sys
from pathlib import Path

import pytest

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent.parent / "backend"))


@pytest.fixture
def app():
    """Create test Flask application."""
    from app import create_app

    app = create_app(config_override={
        "TESTING": True,
        "PRESIDIO_LANGUAGES": ["pl"],
        "PRESIDIO_CONFIG_DIR": str(Path(__file__).parent.parent / "backend" / "config"),
    })
    yield app


@pytest.fixture
def client(app):
    """Create test client."""
    return app.test_client()


@pytest.fixture
def sample_polish_text():
    return "Jan Kowalski, PESEL: 92010212345, email: jan@example.com"


@pytest.fixture
def sample_english_text():
    return "John Smith lives at 123 Main Street, email: john@example.com"
