"""Tests for the FastAPI endpoints wired to the refurbished 4-pillar architecture."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_and_catalog_endpoints() -> None:
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert len(body["websites"]) == 7
    assert body["live_cases"] >= 10

    w = client.get("/api/websites")
    assert w.status_code == 200
    assert len(w.json()["websites"]) == 7

    c = client.get("/api/cases", params={"app_id": "stripe_elements_sandbox"})
    assert c.status_code == 200
    assert len(c.json()) >= 3


def test_openai_models_endpoint_uses_model_picker(monkeypatch) -> None:
    import app.api.routes as routes

    monkeypatch.setattr(
        routes,
        "list_openai_gpt_models",
        lambda api_key=None: {
            "available_models": ["gpt-4o", "gpt-4o-mini"],
            "recommended_model": "gpt-4o-mini",
        },
    )
    r = client.post("/api/openai/models", json={"api_key": "sk-test"})
    assert r.status_code == 200
    assert r.json()["recommended_model"] == "gpt-4o-mini"
