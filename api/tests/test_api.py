import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi.testclient import TestClient

from app.main import app, get_current_user, get_store
from sefastack.synthetic import generate_sample


class FakeStore:
    def __init__(self):
        self.projects = []
        self.runs = []
        self.datasets = []

    async def create_project(self, user_id, name, symbol, timeframe, description=None):
        row = {"id": "p1", "user_id": user_id, "name": name, "symbol": symbol, "timeframe": timeframe, "description": description, "created_at": "now"}
        self.projects.append(row)
        return row

    async def list_projects(self, user_id):
        return self.projects

    async def delete_project(self, user_id, project_id):
        return None

    async def create_dataset(self, row):
        self.datasets.append(row)
        return row

    async def upload_bytes(self, bucket, path, data, content_type):
        return None

    async def create_run(self, row):
        self.runs.append(row)
        return row

    async def get_run(self, user_id, run_id):
        return None

    async def _request(self, method, path, **kw):
        return None


def _override():
    app.dependency_overrides[get_current_user] = lambda: {"id": "u1", "email": "t@example.com"}
    app.dependency_overrides[get_store] = lambda: FakeStore()


def test_health():
    client = TestClient(app)
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_validate_valid_csv(tmp_path):
    _override()
    p = str(tmp_path / "s.csv")
    generate_sample(p, n_trades=300, seed=1)
    client = TestClient(app)
    with open(p, "rb") as f:
        r = client.post("/api/validate", files={"file": ("s.csv", f, "text/csv")})
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True
    assert body["n_trades"] == 300


def test_validate_rejects_bad_csv(tmp_path):
    _override()
    p = str(tmp_path / "bad.csv")
    generate_sample(p, n_trades=300, seed=1)
    with open(p, "a") as f:
        pass
    # Truncate header to force a columns error.
    lines = open(p).read().splitlines()
    lines[0] = "time,symbol"
    open(p, "w").write("\n".join(lines))
    client = TestClient(app)
    with open(p, "rb") as f:
        r = client.post("/api/validate", files={"file": ("bad.csv", f, "text/csv")})
    assert r.status_code == 200
    assert r.json()["ok"] is False


def test_create_project():
    _override()
    client = TestClient(app)
    r = client.post("/api/projects", json={"name": "EURUSD H1", "symbol": "EURUSD", "timeframe": "H1"})
    assert r.status_code == 200
    assert r.json()["symbol"] == "EURUSD"


def test_download_mql5_trade_logger():
    client = TestClient(app)
    r = client.get("/api/mql5/TradeLogger.mqh")
    assert r.status_code == 200
    assert "TradeLogger" in r.text
    assert "TL_Export" in r.text


def test_download_mql5_rejects_unknown():
    client = TestClient(app)
    r = client.get("/api/mql5/Evil.mqh")
    assert r.status_code == 404
