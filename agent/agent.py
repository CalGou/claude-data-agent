"""The agent loop: send the question, run any tools Claude asks for, send results back, repeat."""
import json
import os

import pandas as pd

from agent.tools import TOOL_SCHEMAS, describe_dataset, query_dataset

DEFAULT_MODEL = os.environ.get("AGENT_MODEL", "claude-haiku-4-5")
MAX_TURNS = 8  # hard stop so a confused model can't loop (and spend) forever

SYSTEM_PROMPT = (
    "You answer questions about a CSV dataset using the tools provided. "
    "Never guess numbers: every figure in your answer must come from a tool result. "
    "If a tool returns an error, read it, fix your input and try again. "
    "Keep the final answer short and say which figures you used."
)


def run_tool(df: pd.DataFrame, name: str, tool_input: dict) -> tuple[str, bool]:
    """Dispatch one tool call. Returns (content, is_error)."""
    try:
        if name == "describe_dataset":
            result = describe_dataset(df)
        elif name == "query_dataset":
            result = query_dataset(df, **tool_input)
        else:
            return f"Unknown tool '{name}'", True
        return json.dumps(result, default=str), False
    except (ValueError, TypeError, KeyError) as exc:
        return f"{type(exc).__name__}: {exc}", True


def ask(client, df: pd.DataFrame, question: str, model: str = DEFAULT_MODEL, verbose: bool = False) -> str:
    """Answer one question. `client` is an anthropic.Anthropic() (or a fake in tests)."""
    messages = [{"role": "user", "content": question}]

    for _ in range(MAX_TURNS):
        response = client.messages.create(
            model=model, max_tokens=1024, system=SYSTEM_PROMPT,
            tools=TOOL_SCHEMAS, messages=messages,
        )
        messages.append({"role": "assistant", "content": response.content})

        if response.stop_reason != "tool_use":
            return "".join(b.text for b in response.content if b.type == "text")

        # Claude may ask for several tools in one turn; answer all of them in one user message.
        results = []
        for block in response.content:
            if block.type == "tool_use":
                content, is_error = run_tool(df, block.name, block.input)
                if verbose:
                    print(f"  -> {block.name}({block.input}) {'ERROR ' if is_error else ''}{content[:200]}")
                results.append({"type": "tool_result", "tool_use_id": block.id,
                                "content": content, "is_error": is_error})
        messages.append({"role": "user", "content": results})

    return f"Stopped after {MAX_TURNS} turns without a final answer."