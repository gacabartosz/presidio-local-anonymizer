"""
Unit tests for core.anonymizer pure functions.
These don't need a Flask app.
"""

import sys
from pathlib import Path
import types
from unittest.mock import MagicMock

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))


class FakeResult:
    def __init__(self, entity_type, start, end, score=0.9):
        self.entity_type = entity_type
        self.start = start
        self.end = end
        self.score = score


@pytest.fixture(autouse=True)
def _stub_presidio(monkeypatch):
    if "presidio_anonymizer" not in sys.modules:
        stub = types.ModuleType("presidio_anonymizer")
        class _Engine:
            def anonymize(self, text, analyzer_results, operators):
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
        class _RR(FakeResult): pass
        stub.RecognizerResult = _RR
        sys.modules["presidio_analyzer"] = stub


@pytest.fixture
def cfg():
    return {
        "entities": {
            "PERSON": {"mask": "[OSOBA]"},
            "PL_PESEL": {"mask": "[PESEL]"},
            "EMAIL_ADDRESS": {"mask": "[EMAIL]"},
        }
    }


def test_anonymize_with_mapping_single_entity(cfg):
    from core.anonymizer import anonymize_with_mapping, deanonymize_text

    text = "Email: jan@example.com"
    results = [FakeResult("EMAIL_ADDRESS", 7, 22)]
    masked, mapping = anonymize_with_mapping(text, results, cfg)
    assert masked == "Email: [EMAIL]"
    # Single occurrence of a type doesn't get a number suffix.
    assert mapping == {"[EMAIL]": "jan@example.com"}

    restored, n = deanonymize_text(masked, mapping)
    assert restored == text
    assert n == 1


def test_anonymize_with_mapping_numbered_for_duplicates(cfg):
    from core.anonymizer import anonymize_with_mapping, deanonymize_text

    text = "Jan Kowalski i Anna Nowak, PESEL 92010212345"
    results = [
        FakeResult("PERSON", 0, 12),
        FakeResult("PERSON", 15, 25),
        FakeResult("PL_PESEL", 33, 44),
    ]
    masked, mapping = anonymize_with_mapping(text, results, cfg)
    # Numbering follows document order from the left.
    assert masked == "[OSOBA_1] i [OSOBA_2], PESEL [PESEL]"
    assert mapping == {
        "[OSOBA_1]": "Jan Kowalski",
        "[OSOBA_2]": "Anna Nowak",
        "[PESEL]": "92010212345",
    }
    restored, n = deanonymize_text(masked, mapping)
    assert restored == text
    assert n == 3


def test_deanonymize_handles_long_before_short(cfg):
    """Verify [OSOBA_10] is replaced before [OSOBA_1] - sorted by length desc."""
    from core.anonymizer import deanonymize_text

    masked = "Test [OSOBA_10] vs [OSOBA_1] equal."
    mapping = {"[OSOBA_1]": "Adam", "[OSOBA_10]": "Zofia"}
    restored, n = deanonymize_text(masked, mapping)
    assert restored == "Test Zofia vs Adam equal."
    assert n == 2


def test_deanonymize_empty_mapping_is_noop():
    from core.anonymizer import deanonymize_text
    text = "Nothing here"
    out, n = deanonymize_text(text, {})
    assert out == text
    assert n == 0


def test_anonymize_with_mapping_no_entities_returns_original(cfg):
    from core.anonymizer import anonymize_with_mapping
    out, mapping = anonymize_with_mapping("clean text", [], cfg)
    assert out == "clean text"
    assert mapping == {}
