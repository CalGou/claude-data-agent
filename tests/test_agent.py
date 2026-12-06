"""Tests the agent loop with a fake client, so no API key or network is needed (and CI costs nothing)."""
from types import SimpleNamespace as NS

import pandas as pd

from agent.agent import MAX_TURNS, ask, run
from agent.usage import Usage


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


def tool_block(name, tool_input, id_="toolu_1"):
    return NS(type="tool_use", id=id_, name=name, input=tool_input)


def tool_call(name, tool_input, id_="toolu_1", usage=None):
    return NS(stop_reason="tool_use", content=[tool_block(name, tool_input, id_)], usage=usage)


def final(text, usage=None):
    return NS(stop_reason="end_turn", content=[NS(type="text", text=text)], usage=usage)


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


def test_parallel_tool_calls_all_get_results_in_one_message():
    # One response asking for two tools at once, like Claude does when the calls are independent
    parallel = NS(stop_reason="tool_use", content=[
        NS(type="text", text="I'll check both."),
        tool_block("query_dataset", {"column": "passengers", "agg": "sum"}, id_="toolu_a"),
        tool_block("query_dataset", {"column": "nope", "agg": "sum"}, id_="toolu_b"),
    ])
    client = FakeClient([parallel, final("done")])
    ask(client, DF, "q")

    follow_up = client.requests[1]["messages"]
    # The assistant turn is echoed back unchanged, then ONE user message answers both calls
    assert follow_up[-2]["role"] == "assistant"
    results = follow_up[-1]["content"]
    assert follow_up[-1]["role"] == "user"
    assert [r["tool_use_id"] for r in results] == ["toolu_a", "toolu_b"]
    assert all(r["type"] == "tool_result" for r in results)
    # A failure in one call doesn't stop the other from being answered
    assert results[0]["is_error"] is False and results[0]["content"] == '{"result": 15}'
    assert results[1]["is_error"] is True


def test_usage_is_summed_across_turns():
    client = FakeClient([
        tool_call("describe_dataset", {}, usage=NS(input_tokens=100, output_tokens=20)),
        final("answer", usage=NS(input_tokens=150, output_tokens=30)),
    ])
    result = run(client, DF, "q")
    assert result.answer == "answer"
    assert (result.usage.input_tokens, result.usage.output_tokens, result.usage.api_calls) == (250, 50, 2)
    assert result.tool_calls == ["describe_dataset"]


def test_cost_estimate():
    usage = Usage(input_tokens=1_000_000, output_tokens=200_000)
    assert usage.cost("claude-haiku-4-5") == 1.00 + 0.2 * 5.00
    assert usage.cost("some-unknown-model") is None