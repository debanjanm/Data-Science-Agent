"""Optional AI narrative layer. Not required for the app to work — every
caller must handle a None return (no API key, or the call failed) and fall
back to eda.rule_based_narrative() instead.

A full deepagents supervisor (ported from Project-Shonku's data_analyst
agent.py) is a Phase 2 concern once the Copilot chat page exists — a plain
single LLM call is all this narrative feature needs today.
"""

import logging

from langchain_core.language_models import BaseChatModel

from ai.config import get_settings

logger = logging.getLogger(__name__)


def narrative_available() -> bool:
    """Whether `OPENROUTER_API_KEY` is set, i.e. AI features can run."""
    return get_settings().llm_configured


def get_chat_model(temperature: float = 0.3) -> BaseChatModel | None:
    """A plain LangChain chat model, or None if no API key is set. Shared by
    the narrative helper below and the Copilot page's NL-to-SQL pipeline.
    """
    settings = get_settings()
    if settings.openrouter_api_key is None or not settings.llm_configured:
        return None
    from langchain_openai import ChatOpenAI

    return ChatOpenAI(
        model=settings.agentic_ds_model,
        api_key=settings.openrouter_api_key,
        base_url=settings.openrouter_base_url,
        temperature=temperature,
    )


def generate_narrative(system_prompt: str, user_prompt: str) -> str | None:
    """One chat call returning text, or None if no key is set or the call fails."""
    model = get_chat_model()
    if model is None:
        return None
    try:
        from langchain_core.messages import HumanMessage, SystemMessage

        response = model.invoke(
            [SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)]
        )
        return response.content
    except Exception:
        logger.exception("AI narrative generation failed")
        return None
