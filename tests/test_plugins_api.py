"""Tests for plugin management endpoint."""


def test_list_plugins(client):
    response = client.get("/api/plugins")
    assert response.status_code == 200
    data = response.get_json()
    assert "plugins" in data
    assert "total" in data
    assert isinstance(data["plugins"], list)


def test_entity_registry(client):
    response = client.get("/api/entities/registry")
    assert response.status_code == 200
    data = response.get_json()
    assert "recognizers" in data
    assert "enabled_entities" in data
    assert isinstance(data["recognizers"], list)
