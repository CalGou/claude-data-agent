"""Talks to the MCP server in-process through a real MCP client, so the schema and error handling are tested
exactly as Claude Desktop or Claude Code would see them (no subprocess, no API key)."""
import asyncio
import json

import pandas as pd
from mcp import Client

from mcp_server import create_server

DF = pd.DataFrame({"airport": ["A", "A", "B"], "year": [2023, 2024, 2024], "passengers": [10, 20, 5]})


def call(tool, args):
    async def go():
        async with Client(create_server(DF)) as client:
            return await client.call_tool(tool, args)
    return asyncio.run(go())


def test_lists_the_same_tools_as_the_agent():
    async def go():
        async with Client(create_server(DF)) as client:
            return await client.list_tools()
    names = {t.name for t in asyncio.run(go()).tools}
    assert names == {"describe_dataset", "query_dataset", "compare_periods"}


def test_query_returns_result():
    result = call("query_dataset", {"agg": "sum", "column": "passengers"})
    assert result.is_error is False
    assert json.loads(result.content[0].text) == {"result": 35}


def test_compare_periods_over_mcp():
    result = call("compare_periods", {"column": "passengers", "period_column": "year",
                                      "period_a": "2023", "period_b": "2024"})
    assert json.loads(result.content[0].text)["result"]["pct_change"] == 150.0


def test_bad_input_returns_readable_error():
    # The model must see *why* it failed so it can retry, not just "Error executing tool"
    result = call("query_dataset", {"agg": "sum", "column": "nope"})
    assert result.is_error is True
    assert "Unknown column 'nope'" in result.content[0].text