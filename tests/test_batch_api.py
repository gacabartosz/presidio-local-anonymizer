"""Tests for batch anonymization endpoint."""


def test_batch_anonymize(client):
    response = client.post("/api/anonymize/batch", json={
        "items": [
            {"text": "Email: jan@example.com"},
            {"text": "PESEL: 92010212345"},
        ]
    })
    assert response.status_code == 200
    data = response.get_json()
    assert len(data["results"]) == 2
    assert "stats" in data
    assert data["stats"]["total_items"] == 2


def test_batch_empty_items(client):
    response = client.post("/api/anonymize/batch", json={"items": []})
    assert response.status_code == 400


def test_batch_missing_items(client):
    response = client.post("/api/anonymize/batch", json={})
    assert response.status_code == 400


def test_batch_too_many_items(client):
    items = [{"text": f"item {i}"} for i in range(101)]
    response = client.post("/api/anonymize/batch", json={"items": items})
    assert response.status_code == 400
