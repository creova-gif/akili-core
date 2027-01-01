"""Dashboard data layer: payload helpers + file-serving route."""

import asyncio
import json
import os

import dashboard


def _call(coro):
    return asyncio.run(coro)


def test_integration_status_shape():
    integ = dashboard._integration_status()
    assert len(integ) == 9
    for key, v in integ.items():
        assert set(v) >= {"label", "mark", "handle", "ok"}
        assert isinstance(v["ok"], bool)


def test_agents_shape():
    agents = dashboard._agents()
    assert len(agents) == 5
    names = {a["name"] for a in agents}
    assert names == {"SHIELD", "PULSE", "REACH", "INTEL", "AMPLIFY"}
    for a in agents:
        assert a["desc"] and a["tasks"] and a["command"]


def test_account_count_and_commands():
    assert dashboard._account_count() >= 1  # example config ships accounts
    cmds = dashboard._quick_commands()
    assert len(cmds) >= 5
    assert all("label" in c and "cmd" in c for c in cmds)


def test_uptime_format():
    assert dashboard._uptime().count("h") == 1


def test_streak_data_fallback(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)  # no akili-life dir → default payload
    data = _call(dashboard._streak_data())
    assert data == {"streak": 0, "last_posted": "—", "total_days": 0}


def test_recent_activity_parses_log(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    os.makedirs("logs")
    with open("logs/akili.log", "w") as f:
        f.write("2027-01-01 10:20:30,123 | INFO | SHIELD | Monitoring started\n")
        f.write("garbage line\n")
        f.write("2027-01-01 10:21:00,000 | INFO | httpx | HTTP Request skipped\n")
    entries = _call(dashboard._recent_activity())
    assert len(entries) == 1
    assert entries[0]["source"] == "SHIELD"
    assert entries[0]["ts"] == "10:20"


def test_status_endpoint_payload():
    class Req:  # handler only reads nothing; pass a dummy
        pass

    resp = _call(dashboard.handle_api_status(Req()))
    data = json.loads(resp.text)
    for key in ("timestamp", "uptime", "agents", "integrations",
                "integrations_connected", "integrations_total",
                "repos", "account_count", "quick_commands",
                "snapchat_streak", "activity", "secret_required"):
        assert key in data, key
    assert data["integrations_connected"] <= data["integrations_total"]
    assert data["agent_count"] == 5
