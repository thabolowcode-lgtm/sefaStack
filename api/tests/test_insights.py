import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi.testclient import TestClient

import app.main as main
from app.main import app, get_current_user, get_store


class InsightStore:
    def __init__(self):
        self.runs = {
            "r1": {
                "id": "r1",
                "user_id": "u1",
                "status": "ready",
                "report": {"symbol": "EURUSD", "timeframe": "H1", "seed": 1},
                "insight": None,
            },
            "r2": {
                "id": "r2",
                "user_id": "u1",
                "status": "ready",
                "report": None,
                "insight": None,
            },
        }
        self.updates = []

    async def get_run(self, user_id, run_id):
        return self.runs.get(run_id)

    async def get_ai_settings(self, user_id):
        return {"provider": "deepseek", "api_key": "", "model": ""}

    async def update_run(self, run_id, patch):
        self.updates.append((run_id, patch))
        self.runs[run_id].update(patch)


def _make_client(store):
    app.dependency_overrides[get_current_user] = lambda: {"id": "u1", "email": "t@example.com"}
    app.dependency_overrides[get_store] = lambda: store
    return TestClient(app)


def test_insights_generate_once_and_cache(monkeypatch):
    store = InsightStore()
    calls = {"n": 0}

    async def fake_generate(summary, ai=None):
        calls["n"] += 1
        return {"ok": True, "insight": "cached insight"}

    monkeypatch.setattr(main, "generate_insights", fake_generate)
    client = _make_client(store)

    # Before generation: GET reports nothing cached.
    r = client.get("/api/runs/r1/insights")
    assert r.status_code == 200
    assert r.json() == {"ok": False, "insight": None, "reason": None}

    # First POST generates and caches.
    r = client.post("/api/runs/r1/insights")
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True
    assert body["insight"] == "cached insight"
    assert store.runs["r1"]["insight"] == "cached insight"
    assert calls["n"] == 1

    # Second POST returns the cached value without regenerating.
    r = client.post("/api/runs/r1/insights")
    assert r.status_code == 200
    assert r.json()["insight"] == "cached insight"
    assert calls["n"] == 1

    # GET now returns the cached insight (what a refresh relies on).
    r = client.get("/api/runs/r1/insights")
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True
    assert body["insight"] == "cached insight"


def test_insights_requires_report(monkeypatch):
    store = InsightStore()

    async def fake_generate(summary, ai=None):
        raise AssertionError("should not generate without a report")

    monkeypatch.setattr(main, "generate_insights", fake_generate)
    client = _make_client(store)
    r = client.post("/api/runs/r2/insights")
    assert r.status_code == 409
