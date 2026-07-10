"""WSGI entry point for gunicorn deployment."""
import sys
from pathlib import Path

# Ensure backend is on path
sys.path.insert(0, str(Path(__file__).parent))

from app import create_app

app = create_app()
