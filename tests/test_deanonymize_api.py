"""Tests for deanonymization endpoint."""


def test_deanonymize(client):
    response = client.post("/api/deanonymize", json={
        "anonymized_text": "[OSOBA], PESEL: [PESEL]",
        "mapping": {
            "[OSOBA]": "Jan Kowalski",
            "[PESEL]": "92010212345",
        }
    })
    assert response.status_code == 200
    data = response.get_json()
    assert data["original_text"] == "Jan Kowalski, PESEL: 92010212345"
    assert data["replacements_made"] == 2


def test_deanonymize_missing_fields(client):
    response = client.post("/api/deanonymize", json={
        "anonymized_text": "[OSOBA]"
    })
    assert response.status_code == 400


def test_deanonymize_empty_mapping(client):
    response = client.post("/api/deanonymize", json={
        "anonymized_text": "[OSOBA]",
        "mapping": {}
    })
    assert response.status_code == 200
    data = response.get_json()
    assert data["replacements_made"] == 0
