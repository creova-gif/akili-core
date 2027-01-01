"""SHIELD secret-scan regressions: never flags itself, skips vendor dirs."""

import asyncio
import os

from agents.shield import ShieldAgent


class _Mem:
    async def daily_log(self, msg):
        pass


def test_secret_scan_clean_repo():
    # repo is sanitized; scan should not flag the scanner itself or .venv
    result = asyncio.run(ShieldAgent("x", _Mem())._quick_secret_scan())
    assert "shield.py" not in result
    assert ".venv" not in result


def test_secret_scan_flags_real_marker(tmp_path):
    marker = "sk" + "-ant-realkey123"  # built at runtime so this file isn't flagged
    (tmp_path / "evil.py").write_text(f'KEY = "{marker}"')
    cwd = os.getcwd()
    os.chdir(tmp_path)
    try:
        result = asyncio.run(ShieldAgent("x", _Mem())._quick_secret_scan())
        assert "evil.py" in result
    finally:
        os.chdir(cwd)
