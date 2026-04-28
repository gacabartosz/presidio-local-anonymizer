def test_batch_basic(client):
    resp = client.post(
        "/api/anonymize/batch",
        json={"items": [{"text": "Jan Kowalski"}, {"text": "PESEL: 92010212345"}]},
    )
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["stats"]["total_items"] == 2
    assert len(body["results"]) == 2
    for r in body["results"]:
        assert "anonymized_text" in r
        assert "entities_found" in r


def test_batch_empty_items_400(client):
    resp = client.post("/api/anonymize/batch", json={"items": []})
    assert resp.status_code == 400


def test_batch_missing_items_400(client):
    resp = client.post("/api/anonymize/batch", json={})
    assert resp.status_code == 400


def test_batch_too_many_items_400(client):
    items = [{"text": "x"} for _ in range(101)]
    resp = client.post("/api/anonymize/batch", json={"items": items})
    assert resp.status_code == 400


def test_batch_skips_empty_text_items(client):
    resp = client.post(
        "/api/anonymize/batch",
        json={"items": [{"text": ""}, {"text": "  "}, {"text": "Jan Kowalski"}]},
    )
    body = resp.get_json()
    assert resp.status_code == 200
    assert len(body["results"]) == 3
    # First two are passed through as empty.
    assert body["results"][0]["anonymized_text"] == ""
    assert body["results"][1]["anonymized_text"] == "  "
