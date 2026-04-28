"""
Shared pytest fixtures.

Heavy parts of the stack (Presidio analyzer, spaCy model) are expensive to
boot; for unit tests of the API surface and pure helpers we bypass them.
The real engines are exercised in tests/test_anonymize_integration.py
which is skipped by default - run with `pytest -m integration`.
"""

import os
import sys
import types
from pathlib import Path
from unittest.mock import MagicMock

import pytest

# Make backend/ importable as top-level packages (api.*, core.*) just like
# backend/app.py does at runtime.
ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))


class FakeRecognizerResult:
    """Stand-in for presidio_analyzer.RecognizerResult."""

    def __init__(self, entity_type, start, end, score):
        self.entity_type = entity_type
        self.start = start
        self.end = end
        self.score = score


@pytest.fixture
def fake_config():
    return {
        "language": "pl",
        "threshold": 0.35,
        "entities": {
            "PERSON": {"enabled": True, "mask": "[OSOBA]"},
            "PL_PESEL": {"enabled": True, "mask": "[PESEL]"},
            "EMAIL_ADDRESS": {"enabled": True, "mask": "[EMAIL]"},
            "PHONE_NUMBER": {"enabled": True, "mask": "[TELEFON]"},
        },
    }


@pytest.fixture
def fake_results():
    """A canned analyzer result list. Order is intentionally not by start."""
    return [
        FakeRecognizerResult("PERSON", 0, 12, 0.95),          # Jan Kowalski
        FakeRecognizerResult("PERSON", 17, 27, 0.95),         # Anna Nowak
        FakeRecognizerResult("PL_PESEL", 36, 47, 0.85),       # 92010212345
    ]


@pytest.fixture
def app(monkeypatch, fake_config, fake_results):
    """
    Build a Flask test app without booting Presidio.

    We monkey-patch core.analyzer.build_analyzer to return a fake analyzer
    + fake config, and we run module imports under that patch so the
    blueprint-level singletons in api.anonymize get the fakes.
    """
    fake_analyzer = MagicMock()
    fake_analyzer.analyze.return_value = fake_results

    fake_anonymizer_module = types.SimpleNamespace()

    def _fake_build_analyzer():
        return fake_analyzer, fake_config

    # Provide a stub presidio_anonymizer module if the real one isn't installed,
    # so importing core.anonymizer doesn't crash CI without presidio installed.
    if "presidio_anonymizer" not in sys.modules:
        stub = types.ModuleType("presidio_anonymizer")
        class _Engine:
            def anonymize(self, text, analyzer_results, operators):
                # Apply ops from end to start to avoid index shift.
                out = text
                for r in sorted(analyzer_results, key=lambda r: r.start, reverse=True):
                    op = operators.get(r.entity_type)
                    new_value = op.params.get("new_value") if op else f"[{r.entity_type}]"
                    out = out[: r.start] + new_value + out[r.end:]
                return types.SimpleNamespace(text=out)
        stub.AnonymizerEngine = _Engine
        sub = types.ModuleType("presidio_anonymizer.entities")
        class _OpCfg:
            def __init__(self, name, params):
                self.name, self.params = name, params
        sub.OperatorConfig = _OpCfg
        sys.modules["presidio_anonymizer"] = stub
        sys.modules["presidio_anonymizer.entities"] = sub

    if "presidio_analyzer" not in sys.modules:
        stub = types.ModuleType("presidio_analyzer")
        class _AE: pass
        class _PR: pass
        class _Pat: pass
        class _RR(FakeRecognizerResult): pass
        stub.AnalyzerEngine = _AE
        stub.PatternRecognizer = _PR
        stub.Pattern = _Pat
        stub.RecognizerResult = _RR
        nlp = types.ModuleType("presidio_analyzer.nlp_engine")
        class _Spacy: pass
        class _Provider:
            def __init__(self, *a, **kw): pass
            def create_engine(self): return MagicMock()
        nlp.SpacyNlpEngine = _Spacy
        nlp.NlpEngineProvider = _Provider
        ent = types.ModuleType("presidio_analyzer.entity_recognizer")
        class _ER:
            def __init__(self, *a, **kw): pass
        ent.EntityRecognizer = _ER
        sys.modules["presidio_analyzer"] = stub
        sys.modules["presidio_analyzer.nlp_engine"] = nlp
        sys.modules["presidio_analyzer.entity_recognizer"] = ent

    # Patch the build_analyzer that api.anonymize uses at import time.
    import core.analyzer as analyzer_mod
    monkeypatch.setattr(analyzer_mod, "build_analyzer", _fake_build_analyzer)

    # Force fresh import of api.anonymize so it picks up our patched build_analyzer
    for mod in [m for m in list(sys.modules.keys()) if m.startswith("api.") or m == "app"]:
        del sys.modules[mod]

    import app as app_module  # noqa: E402

    flask_app = app_module.app
    flask_app.config["TESTING"] = True
    return flask_app


@pytest.fixture
def client(app):
    return app.test_client()
