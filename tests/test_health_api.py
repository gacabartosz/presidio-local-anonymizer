"""Tests for health check endpoint."""


def test_health_check_returns_200(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] in ("healthy", "degraded")
    assert "version" in data
    assert data["version"] != "1.0.0"  # Ensure dynamic version


def test_health_check_has_engines(client):
    response = client.get("/api/health")
    data = response.get_json()
    assert "engines" in data
    assert "analyzer" in data["engines"]
    assert "anonymizer" in data["engines"]


def test_health_check_has_languages(client):
    response = client.get("/api/health")
    data = response.get_json()
    assert "languages" in data
    assert isinstance(data["languages"], list)


def test_health_check_has_plugins_count(client):
    response = client.get("/api/health")
    data = response.get_json()
    assert "plugins_loaded" in data
    assert isinstance(data["plugins_loaded"], int)
