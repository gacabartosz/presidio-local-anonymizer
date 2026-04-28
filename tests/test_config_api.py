def test_config_get(client):
    resp = client.get("/api/config")
    assert resp.status_code == 200
    body = resp.get_json()
    assert "language" in body
    assert "threshold" in body
    assert "entities" in body
    assert isinstance(body["entities"], list)
