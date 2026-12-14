"""Typed, env-driven settings (pydantic-settings).

Values come from real environment variables first, then the repo-root ``.env``
file, then the defaults below. Read config through :func:`get_settings` rather
than ``os.environ``.
"""

from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

# ── Paths ────────────────────────────────────────────────────────────────────

ENV_FILE = Path(__file__).resolve().parent.parent / ".env"

# ── Settings ─────────────────────────────────────────────────────────────────


class Settings(BaseSettings):
    """Application settings; field names map to upper-case env vars."""

    model_config = SettingsConfigDict(env_file=ENV_FILE, env_file_encoding="utf-8", extra="ignore")

    # Optional: only the "AI summary" narrative and the Copilot page need a key.
    openrouter_api_key: SecretStr | None = None
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    agentic_ds_model: str = "openai/gpt-4o-mini"

    @property
    def llm_configured(self) -> bool:
        """Whether an OpenRouter key is set, i.e. AI features can run."""
        key = self.openrouter_api_key
        return key is not None and bool(key.get_secret_value().strip())


# ── Accessor ─────────────────────────────────────────────────────────────────


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the process-wide settings, loaded once."""
    return Settings()
