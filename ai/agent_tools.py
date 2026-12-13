"""Phase 9a: LLM-callable Tools wrapping the analysis functions already
built in Phases 1-8. No new analysis logic lives here — every tool below
is a thin function-calling wrapper around `eda.py`/`stats_tests.py`/
`glm.py`/`bayesian.py`/`timeseries.py`/`survival.py`/`sql_pipeline.py`.

Design constraint (see PLAN.md Phase 9a): tool arguments must be JSON-
serializable, so a tool can never take a DataFrame directly — the LLM
passes column *names* (strings), and the tool resolves them against the
currently-loaded dataset. That dataset is bound once, at construction
time, via `build_tools(df, ...)` returning a fresh list of closures — the
same "resolve server-side, never pass raw data through the LLM" shape
Shonku's original `tools.py` used for `dataset_name`/`csv_path`.

Every tool returns a JSON string (errors included, as `{"error": ...}`)
so a tool-calling loop can feed the result straight back as a
`ToolMessage` and — on error — let the model see what went wrong and
retry with different arguments, the same self-correction shape
`sql_pipeline.py` already uses for SQL.

Phase 9c's `run_agent()` is the loop: bind these tools to a model, put
Phase 9b's skill menu in the system prompt, call -> run any requested
tools -> feed results back -> repeat until a plain-language answer comes
back or `MAX_TOOL_CALLS` is hit. Stateless per question, same as the
NL-to-SQL tool it replaces in Copilot — no cross-question memory beyond
what's already shown in the chat history.
"""

import json
from pathlib import Path

import pandas as pd
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import tool

from ai.agent_tool_groups import (  # noqa: F401 (_safe_json re-exported)
    _safe_json,
    bayesian_tools,
    eda_tools,
    glm_tools,
    hypothesis_tools,
    survival_tools,
    timeseries_tools,
)
from ai.skills import skill_menu
from ai.sql_pipeline import nl_to_sql

MAX_TOOL_CALLS = 6


ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MEMORY_DB = str(ROOT / "data" / "agentic_ds.db")  # absolute: the UI runs from frontend/


def build_tools(
    df: pd.DataFrame,
    source_label: str = "dataset",
    model: BaseChatModel | None = None,
    memory_db: str = DEFAULT_MEMORY_DB,
) -> list:
    """Build the full Tool list bound to `df`. Pass `model` (a LangChain
    chat model) to include the NL-to-SQL tool — omitted (None) if no LLM
    is configured, since that specific tool needs one internally
    (`smart_sql_query`'s chain-of-thought SQL generation), unlike every
    other tool here which is plain deterministic code.
    """
    tools = [
        *eda_tools(df),
        *hypothesis_tools(df),
        *glm_tools(df),
        *bayesian_tools(df),
        *timeseries_tools(df),
        *survival_tools(df),
    ]

    # ── SQL (needs a model — omitted if none configured) ────────────

    if model is not None:

        @tool
        def smart_sql_query(question: str) -> str:
            """Answer a natural-language question about the dataset by generating and
            running SQL (schema-aware, self-correcting on error). Use for aggregations,
            filtering, grouping, ranking — anything better expressed as a query than a
            statistical test.
            """
            result = nl_to_sql(
                question=question,
                df=df,
                dataset_label=source_label,
                model=model,
                memory_db=memory_db,
            )
            return json.dumps(result, indent=2, default=str)

        tools.append(smart_sql_query)

    return tools


def run_agent(
    df: pd.DataFrame,
    source_label: str,
    model: BaseChatModel | None,
    question: str,
    memory_db: str = DEFAULT_MEMORY_DB,
) -> dict:
    """One question in, one final answer out. Binds all tools above (plus
    `smart_sql_query`, since `model` is always given here) and the Phase 9b
    skill menu, then loops until the model stops requesting tools or
    `MAX_TOOL_CALLS` is hit. Returns {"answer": str, "tool_calls": [{"tool", "args"}, ...]}
    — the tool_calls list is for a UI to show its work, not required reading.
    """
    tools = build_tools(df, source_label, model=model, memory_db=memory_db)
    tools_by_name = {t.name: t for t in tools}
    model_with_tools = model.bind_tools(tools)

    system_prompt = (
        "You are a data analyst assistant with tools to inspect, test, and model the "
        "currently loaded dataset. Answer the user's question by calling tools as needed, "
        "then give a clear, plain-language final answer citing the actual numbers you found. "
        "Never guess a result you could look up with a tool.\n\n"
        "For multi-step questions, these playbooks name which tools to call and in what "
        "order:\n" + skill_menu()
    )

    messages = [SystemMessage(content=system_prompt), HumanMessage(content=question)]
    calls_made = []

    for _ in range(MAX_TOOL_CALLS):
        response = model_with_tools.invoke(messages)
        messages.append(response)
        if not response.tool_calls:
            return {"answer": response.content, "tool_calls": calls_made}
        for call in response.tool_calls:
            tool_fn = tools_by_name.get(call["name"])
            result = (
                tool_fn.invoke(call["args"])
                if tool_fn
                else json.dumps({"error": f"unknown tool '{call['name']}'"})
            )
            calls_made.append({"tool": call["name"], "args": call["args"]})
            messages.append(ToolMessage(content=result, tool_call_id=call["id"]))

    return {
        "answer": messages[-1].content or "Ran out of steps before reaching a final answer.",
        "tool_calls": calls_made,
    }
