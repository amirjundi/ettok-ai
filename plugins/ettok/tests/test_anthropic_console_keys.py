"""Console keys other than sk-ant-api were treated as OAuth tokens.

A user key (sk-ant-usr-...) went out as Authorization: Bearer with the Claude Code identity,
so a Console account with API credit got "Your credit balance is too low". All keys here are fake.

Run with:  .venv/Scripts/python -m pytest plugins/ettok/tests/test_anthropic_console_keys.py -q
"""
from __future__ import annotations

import json
import tempfile
from pathlib import Path

import pytest

from agent.anthropic_credentials import _is_oauth_token

FAKE = "x" * 40


@pytest.mark.parametrize("key, oauth", [
    (f"sk-ant-api03-{FAKE}", False),
    (f"sk-ant-usr-{FAKE}", False),
    (f"sk-ant-svc01-{FAKE}", False),
    (f"sk-ant-admin01-{FAKE}", False),
    (f"sk-ant-oat01-{FAKE}", True),
    (f"eyJhbGciOiJSUzI1NiJ9.{FAKE}.sig", True),
    ("", False),
])
def test_each_prefix_is_classified(key, oauth):
    assert _is_oauth_token(key) is oauth


def _client(key):
    from agent.anthropic_adapter import build_anthropic_client
    return build_anthropic_client(key, "https://api.anthropic.com")


def test_a_user_key_goes_out_as_x_api_key_without_the_claude_code_identity():
    client = _client(f"sk-ant-usr-{FAKE}")
    headers = {k.lower(): v for k, v in client._custom_headers.items()}

    assert client.api_key == f"sk-ant-usr-{FAKE}"
    assert client.auth_token is None
    assert "claude-code" not in headers.get("user-agent", "")
    assert "x-app" not in headers
    assert "oauth" not in headers.get("anthropic-beta", "")


def test_an_oauth_token_still_goes_out_as_bearer():
    client = _client(f"sk-ant-oat01-{FAKE}")

    assert client.auth_token == f"sk-ant-oat01-{FAKE}"
    assert client.api_key is None


def test_an_admin_key_is_refused_with_a_clear_message():
    with pytest.raises(ValueError, match="Admin API key"):
        _client(f"sk-ant-admin01-{FAKE}")


@pytest.fixture
def hermes_home(monkeypatch):
    home = Path(tempfile.mkdtemp())
    monkeypatch.setenv("HERMES_HOME", str(home))
    for var in ("ANTHROPIC_API_KEY", "ANTHROPIC_TOKEN", "CLAUDE_CODE_OAUTH_TOKEN"):
        monkeypatch.delenv(var, raising=False)
    return home


def test_a_key_constructed_as_oauth_becomes_an_api_key():
    """What `ettok auth add` and the .env seed both build."""
    from agent.credential_pool import AUTH_TYPE_API_KEY, AUTH_TYPE_OAUTH, PooledCredential

    entry = PooledCredential(provider="anthropic", id="a1", label="k", auth_type=AUTH_TYPE_OAUTH,
                             priority=0, source="manual", access_token=f"sk-ant-usr-{FAKE}")
    assert entry.auth_type == AUTH_TYPE_API_KEY

    oat = PooledCredential(provider="anthropic", id="a2", label="t", auth_type=AUTH_TYPE_API_KEY,
                           priority=0, source="manual", access_token=f"sk-ant-oat01-{FAKE}")
    assert oat.auth_type == AUTH_TYPE_OAUTH


def test_a_wrongly_saved_oauth_entry_is_healed_on_load(hermes_home):
    from agent.credential_pool import AUTH_TYPE_API_KEY, load_pool

    (hermes_home / "auth.json").write_text(json.dumps({"version": 1, "credential_pool": {"anthropic": [{
        "id": "a1", "label": "console", "auth_type": "oauth", "priority": 0, "source": "manual",
        "access_token": f"sk-ant-usr-{FAKE}"}]}}), encoding="utf-8")

    entries = load_pool("anthropic").entries()

    assert [e.auth_type for e in entries if e.id == "a1"] == [AUTH_TYPE_API_KEY]
    saved = json.loads((hermes_home / "auth.json").read_text(encoding="utf-8"))
    assert saved["credential_pool"]["anthropic"][0]["auth_type"] == AUTH_TYPE_API_KEY


def test_a_key_from_env_is_an_api_key(hermes_home, monkeypatch):
    from agent.credential_pool import AUTH_TYPE_API_KEY, load_pool

    monkeypatch.setenv("ANTHROPIC_API_KEY", f"sk-ant-usr-{FAKE}")

    entries = [e for e in load_pool("anthropic").entries() if e.access_token == f"sk-ant-usr-{FAKE}"]

    assert entries and all(e.auth_type == AUTH_TYPE_API_KEY for e in entries)
