def test_anonymize_returns_400_when_text_missing(client):
    resp = client.post("/api/anonymize", json={})
    assert resp.status_code == 400
    body = resp.get_json()
    assert body["error"] == "Invalid request"


def test_anonymize_returns_400_for_empty_text(client):
    resp = client.post("/api/anonymize", json={"text": "   "})
    assert resp.status_code == 400


def test_anonymize_default_response_shape(client):
    resp = client.post("/api/anonymize", json={"text": "Jan Kowalski i Anna Nowak, PESEL: 92010212345"})
    assert resp.status_code == 200
    body = resp.get_json()
    # Default response keeps original_text + anonymized_text + entities + stats.
    assert "original_text" in body
    assert "anonymized_text" in body
    assert "entities_found" in body
    assert "stats" in body
    # Default path does NOT return mapping.
    assert "mapping" not in body


def test_anonymize_with_return_mapping_uses_numbered_masks(client):
    resp = client.post(
        "/api/anonymize",
        json={
            "text": "Jan Kowalski i Anna Nowak, PESEL: 92010212345",
            "return_mapping": True,
        },
    )
    assert resp.status_code == 200
    body = resp.get_json()
    assert "mapping" in body
    # Two PERSONs => numbered masks. PESEL is single => unnumbered.
    masks = set(body["mapping"].keys())
    assert "[OSOBA_1]" in masks
    assert "[OSOBA_2]" in masks
    assert "[PESEL]" in masks


def test_request_too_large_returns_413(client, app):
    # Force a tiny limit so we don't have to send a megabyte of JSON.
    app.config["MAX_CONTENT_LENGTH"] = 100
    big = "x" * 500
    resp = client.post("/api/anonymize", data=f'{{"text":"{big}"}}', content_type="application/json")
    assert resp.status_code == 413
    body = resp.get_json()
    assert body["error"] == "Payload too large"


def test_logs_endpoint_does_not_leak_original_text(client):
    client.post("/api/anonymize", json={"text": "PESEL 92010212345"})
    resp = client.get("/api/logs?limit=5")
    assert resp.status_code == 200
    body = resp.get_json()
    assert "logs" in body
    if body["logs"]:
        entry = body["logs"][0]
        # The privacy fix: original_text must not be persisted.
        assert "original_text" not in entry
        assert "anonymized_text" in entry
        assert "entity_types" in entry
        assert "text_length" in entry


def test_logs_clear(client):
    client.post("/api/anonymize", json={"text": "Test PESEL 92010212345"})
    resp = client.post("/api/logs/clear")
    assert resp.status_code == 200
    after = client.get("/api/logs").get_json()
    assert after["total"] == 0
