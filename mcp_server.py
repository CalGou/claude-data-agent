"""Expose the same tools as an MCP server, so any MCP client (Claude Desktop, Claude Code, ...) can query a CSV.

    python mcp_server.py data/flights.csv

The agent loop in agent/agent.py and this server shares agent/tools.py: the tool logic is written once,
and MCP is just a different way of exposing it. Here the client's model does the reasoning, not our loop.
Needs mcp>=2 (in v1 the class was called FastMCP).
"""
import sys

import pandas as pd
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from agent.tools import compare_periods, describe_dataset, query_dataset

def _as_tool_error(fn, *args, **kwargs) -> dict:
    """Run a tool, turning our ValueErrors into ToolError.

    MCPServer only passes a ToolError's message to the client. Any other exception is treated as a crash
    and the model just sees "Error executing tool", so it can't fix its input. Same idea as is_error in agent.py.
    """
    try:
        return fn(*args, **kwargs)
    except ValueError as exc:
        raise ToolError(str(exc)) from exc

def create_server(df: pd.DataFrame) -> MCPServer:
    """Build a server bound to one DataFrame. A function (not a module global) so tests can pass their own data."""
    server = MCPServer("claude-data-agent", instructions=(
        "Query a CSV dataset. Call describe_dataset first to learn the column names."
        "Every figure you report should come from a tool result."
    ))

    # MCPServer builds each tool's JSON schema from the type hints and docstring, so these thin wrappers
    # exist to drop the `df` parameter (the client never sees the DataFrame) and give MCP-facing docs.
    @server.tool(name="describe_dataset")
    def describe() -> dict:
        """Get the dataset's columns, their types, the row count and 3 sample rows. Call this first."""
        return _as_tool_error(describe_dataset, df)

    @server.tool(name="query_dataset")
    def query(agg: str, column: str | None=None, group_by: str | None=None, filter_column: str | None=None, filter_value: str | None=None) -> dict:
        """Aggregate the dataset: optional equality filter (filter_column == filter_value), optional
        group-by, then one aggregation (sum, mean, min, max, count) on one column."""
        return _as_tool_error(query_dataset, df, group_by=group_by, column=column, agg=agg, filter_column=filter_column, filter_value=filter_value)

    @server.tool(name="compare_periods")
    def compare(column: str, period_column: str, period_a: str, period_b: str, group_by: str | None=None) -> dict:
        """Compare a numeric column between two periods (e.g. two years): both totals, the change
        and the % change, optionally broken down by one column."""
        return _as_tool_error(compare_periods, df, column, period_column, period_a, period_b, group_by=group_by)

    return server

if __name__ == "__main__":
    if len(sys.argv) !=2:
        sys.exit("Usage: python mcp_server.py <file.csv>")
    # stdio transport: the client launches this script and talks to it over stdin/stdout,
    # so nothing else may print to stdout.
    create_server(pd.read_csv(sys.argv[1])).run(transport="stdio")
