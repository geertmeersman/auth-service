"""Tests for auth-service."""

import pytest

from app import app as flask_app


@pytest.fixture()
def client():
    """Create test client."""
    flask_app.config["TESTING"] = True
    with flask_app.test_client() as c:
        yield c


def test_health(client):
    """Health endpoint returns ok."""
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.get_json() == {"status": "ok"}


def test_login_missing_api_key(client):
    """Login without API key returns 401."""
    resp = client.post("/mbrella/login", json={"email": "a@b.com", "password": "x"})
    assert resp.status_code == 401


def test_login_wrong_api_key(client):
    """Login with wrong API key returns 401."""
    resp = client.post(
        "/mbrella/login",
        json={"email": "a@b.com", "password": "x"},
        headers={"X-API-Key": "wrongkey"},
    )
    assert resp.status_code == 401


def test_login_unknown_provider(client):
    """Login with unknown provider returns 404."""
    resp = client.post(
        "/unknown/login",
        json={"email": "a@b.com", "password": "x"},
        headers={"X-API-Key": "changeme"},
    )
    assert resp.status_code == 404


def test_login_missing_body(client):
    """Login without body returns 400."""
    resp = client.post("/mbrella/login", headers={"X-API-Key": "changeme"})
    assert resp.status_code == 400


def test_login_missing_password(client):
    """Login without password returns 400."""
    resp = client.post(
        "/mbrella/login",
        json={"email": "a@b.com"},
        headers={"X-API-Key": "changeme"},
    )
    assert resp.status_code == 400


def test_luminus_login_missing_api_key(client):
    """Luminus login without API key returns 401."""
    resp = client.post("/luminus/login", json={"email": "a@b.com", "password": "x"})
    assert resp.status_code == 401
