"""The agent loop: send the question, run any tools Claude asks for, send results back, repeat."""
import json
import os
from dataclasses import dataclass, field

import pandas as pd

from agent.tools import TOOL_SCHEMAS, TOOLS
from agent.usage import Usage

DEFAULT_MODEL = os.environ.get("AGENT_MODEL", "claude-haiku-4-5")
MAX_TURNS = 8  # hard stop so a confused model can't loop (and spend) forever

SYSTEM_PROMPT = (
    "You answer questions about a CSV dataset using the tools provided. "
    "Never guess numbers: every figure in your answer must come from a tool result. "
    "For growth or % change questions use compare_periods rather than calculating yourself. "
    "If a tool returns an error, read it, fix your input and try again. "
    "Keep the final answer short and say which figures you used."
)


@dataclass
class AgentResult:
    answer: str
    usage: Usage = field(default_factory=Usage)
    tool_calls: list[str] = field(default_factory=list) # tool names in call order, handy for evals


def run_tool(df: pd.DataFrame, name: str, tool_input: dict) -> tuple[str, bool]:
    """Dispatch one tool call. Returns (content, is_error)."""
    if name not in TOOLS:
        return f"Unknown tool '{name}'", True
    try:
        return json.dumps(TOOLS[name](df, **tool_input), default=str), False
    except (ValueError, TypeError, KeyError) as exc:
        return f"{type(exc).__name__}: {exc}", True


def run(client, df: pd.DataFrame, question: str, model: str = DEFAULT_MODEL, verbose: bool = False) -> AgentResult:
    """Answer one question and report token usage. `client` is an anthropic.Anthropic() (or a fake in tests)."""
    messages = [{"role": "user", "content": question}]
    result = AgentResult(answer="")

    for _ in range(MAX_TURNS):
        response = client.messages.create(
            model=model, max_tokens=1024, system=SYSTEM_PROMPT,
            tools=TOOL_SCHEMAS, messages=messages,
        )
        result.usage.add(getattr(response, "usage", None))
        messages.append({"role": "assistant", "content": response.content})

        if response.stop_reason != "tool_use":
            result.answer = "".join(b.text for b in response.content if b.type == "text")
            return result

        # Claude may ask for several tools in one turn (parallel tool use). Every tool_use block
        # must get a tool_result with the matching id, all in ONE user message, or the API rejects it.
        results = []
        for block in response.content:
            if block.type == "tool_use":
                content, is_error = run_tool(df, block.name, block.input)
                result.tool_calls.append(block.name)
                if verbose:
                    print(f"  -> {block.name}({block.input}) {'ERROR ' if is_error else ''}{content[:200]}")
                results.append({"type": "tool_result", "tool_use_id": block.id,
                                "content": content, "is_error": is_error})
            messages.append({"role": "user", "content": results})

        result.answer = f"Stopped after {MAX_TURNS} turns without a final answer."
        return result


def ask(client, df: pd.DataFrame, question: str, model: str = DEFAULT_MODEL, verbose: bool = False) -> str:
    """Answer one question. `client` is an anthropic.Anthropic() (or a fake in tests)."""
    return run(client, df, question, model=model, verbose=verbose).answer