"""Tests for configuration endpoint."""


def test_get_config(client):
    response = client.get("/api/config")
    assert response.status_code == 200
    data = response.get_json()
    assert "entities" in data
    assert "threshold" in data
    assert isinstance(data["entities"], list)


def test_config_has_entities(client):
    response = client.get("/api/config")
    data = response.get_json()
    entity_names = [e["name"] for e in data["entities"]]
    assert "EMAIL_ADDRESS" in entity_names
    assert "PL_PESEL" in entity_names
