"""Config loaders: *_env resolution, example fallback, describe_accounts."""

from config import accounts


def test_resolve_env_fields(monkeypatch):
    monkeypatch.setenv("AKILI_TEST_TOKEN_X", "resolved!")
    out = accounts._resolve({"handle": "@me", "token_env": "AKILI_TEST_TOKEN_X"})
    assert out["token"] == "resolved!"
    assert out["handle"] == "@me"
    assert "token_env" not in out


def test_resolve_missing_env_yields_empty():
    out = accounts._resolve({"token_env": "AKILI_DEFINITELY_UNSET_VAR"})
    assert out["token"] == ""


def test_resolve_nested():
    out = accounts._resolve({"outer": {"inner_env": "AKILI_DEFINITELY_UNSET_VAR", "x": 1}})
    assert out["outer"]["inner"] == ""
    assert out["outer"]["x"] == 1


def test_example_config_loads():
    assert isinstance(accounts.INSTAGRAM_ACCOUNTS, dict)
    assert isinstance(accounts.GITHUB_CONFIG.get("repos"), list)
    assert accounts.OWNER_NAME


def test_describe_accounts():
    text = accounts.describe_accounts()
    assert isinstance(text, str) and text
    assert "- Instagram:" in text  # example config ships an IG account


def test_knowledge_and_services_loaders():
    from config.knowledge_loader import KNOWLEDGE_BASES, get_knowledge_for_agent
    from config.services import SERVICE_CATALOG, get_service_context_for_agent
    assert isinstance(KNOWLEDGE_BASES, dict)
    assert isinstance(SERVICE_CATALOG, dict)
    assert isinstance(get_knowledge_for_agent("pulse"), str)
    assert isinstance(get_service_context_for_agent("intel"), str)
