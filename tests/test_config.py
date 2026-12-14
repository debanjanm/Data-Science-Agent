"""Settings load from env vars with typed defaults; the API key stays masked."""

import pytest

from ai.config import Settings


def _settings(monkeypatch: pytest.MonkeyPatch, **env: str) -> Settings:
    for key in ("OPENROUTER_API_KEY", "AGENTIC_DS_MODEL"):
        monkeypatch.delenv(key, raising=False)
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    return Settings(_env_file=None)


def test_defaults_without_key(monkeypatch):
    s = _settings(monkeypatch)
    assert s.agentic_ds_model == "openai/gpt-4o-mini"
    assert s.llm_configured is False


def test_key_and_model_from_env(monkeypatch):
    s = _settings(monkeypatch, OPENROUTER_API_KEY="sk-test", AGENTIC_DS_MODEL="x/y")
    assert s.llm_configured is True
    assert s.agentic_ds_model == "x/y"
    assert "sk-test" not in repr(s)


def test_blank_key_counts_as_unset(monkeypatch):
    assert _settings(monkeypatch, OPENROUTER_API_KEY="  ").llm_configured is False
