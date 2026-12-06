import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi.testclient import TestClient

from app import deepseek as ds
from app.main import app, get_current_user, get_store


def test_parse_json_object_plain():
    assert ds._parse_json_object('{"ok": true, "code": "x"}') == {"ok": True, "code": "x"}


def test_parse_json_object_fenced():
    fence = chr(96) * 3
    body = fence + "json" + chr(10) + '{"ok": true, "code": "x"}' + chr(10) + fence
    assert ds._parse_json_object(body) == {"ok": True, "code": "x"}


def test_parse_json_object_invalid():
    assert ds._parse_json_object("not json") is None
    assert ds._parse_json_object(None) is None
    assert ds._parse_json_object(["a"]) is None


def test_parse_json_object_wrapped_in_prose():
    body = 'Sure, here you go: {"ok": true, "code": "int OnInit(){return 0;}"} Hope that helps.'
    assert ds._parse_json_object(body) == {"ok": True, "code": "int OnInit(){return 0;}"}


def test_parse_json_object_nested_braces_in_string():
    body = '{"ok": true, "code": "void f(){ if(x){ y(); } }"}'
    assert ds._parse_json_object(body) == {"ok": True, "code": "void f(){ if(x){ y(); } }"}


def test_parse_json_object_truncated():
    body = '{"ok": true, "code": "int OnInit(){return 0;}"'
    assert ds._parse_json_object(body) is None


def test_modify_ea_requires_key(monkeypatch):
    monkeypatch.setattr(ds.settings, "deepseek_api_key", "")
    r = asyncio.run(ds.modify_ea("int OnInit(){return 0;}", {}))
    assert r["ok"] is False
    assert "not configured" in r["reason"]


def test_modify_ea_source_too_long(monkeypatch):
    monkeypatch.setattr(ds.settings, "deepseek_api_key", "sk-test")
    r = asyncio.run(ds.modify_ea("x" * 100001, {}))
    assert r["ok"] is False
    assert "too long" in r["reason"]


class _RunStore:
    def __init__(self):
        self.runs = {"r1": {"id": "r1", "user_id": "u1", "timeframe": "H1", "verdict": "pass"}}

    async def get_run(self, user_id, run_id):
        return self.runs.get(run_id)

    async def get_ai_settings(self, user_id):
        return {"provider": "deepseek", "api_key": "", "model": ""}


def test_modify_ea_endpoint(monkeypatch):
    async def _fake_modify(source, context, ai=None):
        return {"ok": True, "code": "// modified", "summary": "done", "warnings": []}

    monkeypatch.setattr("app.main.modify_ea", _fake_modify)
    app.dependency_overrides[get_current_user] = lambda: {"id": "u1", "email": "t@example.com"}
    app.dependency_overrides[get_store] = lambda: _RunStore()

    client = TestClient(app)
    r = client.post("/api/runs/r1/modify-ea", json={"source": "int OnInit(){return 0;}"})
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True
    assert body["code"] == "// modified"
    assert body["warnings"] == []


def test_modify_ea_logger_requires_key(monkeypatch):
    monkeypatch.setattr(ds.settings, "deepseek_api_key", "")
    r = asyncio.run(ds.modify_ea_logger("int OnInit(){return 0;}"))
    assert r["ok"] is False
    assert "not configured" in r["reason"]


def test_wire_logger_endpoint(monkeypatch):
    async def _fake_logger(source, ai=None):
        return {"ok": True, "code": "// logger added", "summary": "done", "warnings": []}

    monkeypatch.setattr("app.main.modify_ea_logger", _fake_logger)
    app.dependency_overrides[get_current_user] = lambda: {"id": "u1", "email": "t@example.com"}

    client = TestClient(app)
    r = client.post("/api/wire-logger", json={"source": "int OnInit(){return 0;}"})
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True
    assert body["code"] == "// logger added"
