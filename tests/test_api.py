"""API handlers: command auth, agent routing, core dispatch, status endpoints."""

import asyncio
import json
import os

from api.handlers import (
    _route_command, handle_api_command, handle_api_root,
    handle_api_health, handle_api_platforms,
)


class FakeRequest:
    """Minimal stand-in for aiohttp.web.Request — the handlers only
    touch .json() and .app."""

    def __init__(self, body=None, app=None):
        self._body = body or {}
        self.app = app or {}

    async def json(self):
        return self._body


def _call(coro):
    return asyncio.run(coro)


def _json(resp):
    return json.loads(resp.text)


# ── routing map ──────────────────────────────────────────────

def test_route_command_agent_keywords():
    assert _route_command("run a github security scan") == "SHIELD"
    assert _route_command("write an instagram post") == "PULSE"
    assert _route_command("reply to that email") == "REACH"
    assert _route_command("research vc investors") == "INTEL"
    assert _route_command("promote my music on spotify") == "AMPLIFY"
    assert _route_command("hello there") == "AKILI"


# ── auth + validation ───────────────────────────────────────

def test_command_503_when_secret_unset(monkeypatch):
    monkeypatch.delenv("AKILI_API_SECRET", raising=False)
    resp = _call(handle_api_command(FakeRequest({"command": "hi", "secret": "x"})))
    assert resp.status == 503


def test_command_401_wrong_secret(monkeypatch):
    monkeypatch.setenv("AKILI_API_SECRET", "s3cret")
    resp = _call(handle_api_command(FakeRequest({"command": "hi", "secret": "nope"})))
    assert resp.status == 401


def test_command_400_empty(monkeypatch):
    monkeypatch.setenv("AKILI_API_SECRET", "s3cret")
    resp = _call(handle_api_command(FakeRequest({"command": "", "secret": "s3cret"})))
    assert resp.status == 400


def test_command_400_bad_json(monkeypatch):
    monkeypatch.setenv("AKILI_API_SECRET", "s3cret")

    class BadJson(FakeRequest):
        async def json(self):
            raise ValueError("nope")

    resp = _call(handle_api_command(BadJson()))
    assert resp.status == 400


# ── live core dispatch ──────────────────────────────────────

class StubCore:
    def __init__(self):
        self.calls = []

    async def route_command(self, text, chat_id):
        self.calls.append((text, chat_id))
        return f"<b>OK:</b> ran '{text}' <i>done</i>"


def test_command_routes_through_core(monkeypatch):
    monkeypatch.setenv("AKILI_API_SECRET", "s3cret")
    monkeypatch.setenv("AKILI_OWNER_CHAT_ID", "42")
    core = StubCore()
    app = {"akili_core": core}
    resp = _call(handle_api_command(FakeRequest(
        {"command": "health check all platforms", "secret": "s3cret"}, app)))
    assert resp.status == 200
    data = _json(resp)
    assert core.calls == [("health check all platforms", "42")]
    assert data["response"] == "OK: ran 'health check all platforms' done"
    assert "<b>" not in data["response"]  # telegram markup stripped


def test_command_core_none_result(monkeypatch):
    monkeypatch.setenv("AKILI_API_SECRET", "s3cret")

    class NoneCore(StubCore):
        async def route_command(self, text, chat_id):
            return None

    resp = _call(handle_api_command(FakeRequest(
        {"command": "x", "secret": "s3cret"}, {"akili_core": NoneCore()})))
    assert resp.status == 200
    assert _json(resp)["response"] == "Done."


# ── read-only endpoints ─────────────────────────────────────

def test_api_root():
    data = _json(_call(handle_api_root(FakeRequest())))
    assert data["status"] == "online"
    assert len(data["agents"]) == 5


def test_api_health():
    data = _json(_call(handle_api_health(FakeRequest())))
    assert data["status"] == "all_systems_operational"


def test_api_platforms():
    data = _json(_call(handle_api_platforms(FakeRequest())))
    assert data["total"] == 8
    assert 0 <= data["connected"] <= 8
    assert data["percentage"] == round(data["connected"] / 8 * 100)
