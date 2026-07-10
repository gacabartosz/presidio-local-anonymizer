"""Tests for anonymization endpoint."""


def test_anonymize_polish_email(client, sample_polish_text):
    response = client.post("/api/anonymize", json={"text": sample_polish_text})
    assert response.status_code == 200
    data = response.get_json()
    assert "[EMAIL]" in data["anonymized_text"]
    assert "jan@example.com" not in data["anonymized_text"]


def test_anonymize_empty_text(client):
    response = client.post("/api/anonymize", json={"text": ""})
    assert response.status_code == 400


def test_anonymize_missing_text(client):
    response = client.post("/api/anonymize", json={})
    assert response.status_code == 400


def test_anonymize_no_body(client):
    response = client.post("/api/anonymize")
    assert response.status_code in (400, 415)


def test_anonymize_response_shape(client, sample_polish_text):
    response = client.post("/api/anonymize", json={"text": sample_polish_text})
    data = response.get_json()
    assert "original_text" in data
    assert "anonymized_text" in data
    assert "entities_found" in data
    assert "stats" in data
    assert "total_entities" in data["stats"]
    assert "processing_time_ms" in data["stats"]


def test_anonymize_with_entity_filter(client, sample_polish_text):
    response = client.post("/api/anonymize", json={
        "text": sample_polish_text,
        "entities": ["EMAIL_ADDRESS"],
    })
    assert response.status_code == 200
    data = response.get_json()
    for entity in data["entities_found"]:
        assert entity["type"] == "EMAIL_ADDRESS"


def test_anonymize_with_language(client, sample_polish_text):
    response = client.post("/api/anonymize", json={
        "text": sample_polish_text,
        "language": "pl",
    })
    assert response.status_code == 200
    data = response.get_json()
    assert data.get("language") == "pl"


def test_anonymize_with_return_mapping(client, sample_polish_text):
    response = client.post("/api/anonymize", json={
        "text": sample_polish_text,
        "return_mapping": True,
    })
    assert response.status_code == 200
    data = response.get_json()
    assert "mapping" in data


def test_anonymize_pesel(client):
    response = client.post("/api/anonymize", json={
        "text": "PESEL: 92010212345",
    })
    assert response.status_code == 200
    data = response.get_json()
    assert "[PESEL]" in data["anonymized_text"]
