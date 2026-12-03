"""Tests the agent loop with a fake client, so no API key or network is needed (and CI costs nothing)."""
from types import SimpleNamespace as NS

import pandas as pd

from agent.agent import MAX_TURNS, ask


class FakeClient:
    """Returns scripted responses in order and records every request it receives."""

    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []
        self.messages = self

    def create(self, **kwargs):
        # copy messages: the agent keeps appending to the same list after this call
        self.requests.append({**kwargs, "messages": list(kwargs["messages"])})
        return self.responses.pop(0)


def tool_call(name, tool_input, id_="toolu_1"):
    return NS(stop_reason="tool_use", content=[NS(type="tool_use", id=id_, name=name, input=tool_input)])


def final(text):
    return NS(stop_reason="end_turn", content=[NS(type="text", text=text)])


DF = pd.DataFrame({"airport": ["A", "B"], "passengers": [10, 5]})


def test_runs_tool_and_returns_final_answer():
    client = FakeClient([tool_call("query_dataset", {"column": "passengers", "agg": "sum"}), final("15 passengers")])
    assert ask(client, DF, "How many passengers?") == "15 passengers"
    # Second request must carry the tool result back, linked by tool_use_id
    result = client.requests[1]["messages"][-1]["content"][0]
    assert result["tool_use_id"] == "toolu_1"
    assert result["content"] == '{"result": 15}'
    assert result["is_error"] is False


def test_tool_error_is_sent_back_not_raised():
    client = FakeClient([tool_call("query_dataset", {"column": "nope", "agg": "sum"}), final("Sorry")])
    ask(client, DF, "q")
    result = client.requests[1]["messages"][-1]["content"][0]
    assert result["is_error"] is True
    assert "Unknown column" in result["content"]


def test_stops_after_max_turns():
    client = FakeClient([tool_call("describe_dataset", {}) for _ in range(MAX_TURNS)])
    assert "Stopped after" in ask(client, DF, "q")
    assert len(client.requests) == MAX_TURNS