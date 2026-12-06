# Claude Data Agent

Ask questions about a CSV file in plain English. A Claude agent answers by calling
tools that query the data, so every number in the answer comes from the data, not the model.

## Example

      
    (.venv) PS C:\Users\callu\claude-data-agent> python main.py data/flights.csv "How many passengers did Belfast International handle in 2024?"
  -> describe_dataset({}) {"rows": 10, "columns": {"year": "int64", "airport": "str", "route_type": "str", "passengers": "int64"}, "sample": [{"year": 2023, "airport": "Belfast International", "route_type": "domestic", "passen
  -> query_dataset({'agg': 'sum', 'column': 'passengers', 'filter_column': 'airport', 'filter_value': 'Belfast International', 'group_by': 'year'}) {"result": {"2023": 6200000, "2024": 6700000}}
Based on the dataset, **Belfast International handled 6,700,000 passengers in 2024**.

(.venv) PS C:\Users\callu\claude-data-agent> python main.py data/flights.csv "Which airport grew most between 2023 and 2024?"         
  -> describe_dataset({}) {"rows": 10, "columns": {"year": "int64", "airport": "str", "route_type": "str", "passengers": "int64"}, "sample": [{"year": 2023, "airport": "Belfast International", "route_type": "domestic", "passen
  -> query_dataset({'agg': 'sum', 'column': 'passengers', 'group_by': 'airport', 'filter_column': 'year', 'filter_value': '2023'}) {"result": {"Belfast International": 6200000, "City of Derry": 190000, "George Best Belfast City": 2450000}}
  -> query_dataset({'agg': 'sum', 'column': 'passengers', 'group_by': 'airport', 'filter_column': 'year', 'filter_value': '2024'}) {"result": {"Belfast International": 6700000, "City of Derry": 200000, "George Best Belfast City": 2600000}}
Based on the data, here are the passenger changes from 2023 to 2024:

- **Belfast International**: 6,200,000 → 6,700,000 (growth of 500,000)
- **City of Derry**: 190,000 → 200,000 (growth of 10,000)
- **George Best Belfast City**: 2,450,000 → 2,600,000 (growth of 150,000)

**Belfast International grew the most between 2023 and 2024**, with an increase of 500,000 passengers.

(.venv) PS C:\Users\callu\claude-data-agent> python main.py data/flights.csv "What was the average passenger count per route type?"
  -> describe_dataset({}) {"rows": 10, "columns": {"year": "int64", "airport": "str", "route_type": "str", "passengers": "int64"}, "sample": [{"year": 2023, "airport": "Belfast International", "route_type": "domestic", "passen
  -> query_dataset({'agg': 'mean', 'column': 'passengers', 'group_by': 'route_type'}) {"result": {"domestic": 1481666.6666666667, "international": 2362500.0}}
Based on the dataset, here are the average passenger counts per route type:

- **Domestic routes**: 1,481,667 passengers
- **International routes**: 2,362,500 passengers

International routes had a significantly higher average passenger count, with about 881,000 more passengers on average compared to domestic routes.

(.venv) PS C:\Users\callu\claude-data-agent> python main.py data/flights.csv "How many passengers flew to Spain?"                  
  -> describe_dataset({}) {"rows": 10, "columns": {"year": "int64", "airport": "str", "route_type": "str", "passengers": "int64"}, "sample": [{"year": 2023, "airport": "Belfast International", "route_type": "domestic", "passen
I can see the dataset has information about airports, route types, and passengers, but I don't see a specific column indicating the destination country (Spain). The dataset appears to show airport and route type data rather than specific flight destinations.

Could you clarify:
1. Is there additional information in the dataset about flight destinations to Spain that I should look for?
2. Or are you asking about a specific airport or route type that connects to Spain?

Alternatively, if you can provide more details about how Spain flights are indicated in this dataset (for example, if certain airports primarily serve Spain routes), I can help you find that information.

## How it works

1. The question and three tool schemas (`describe_dataset`, `query_dataset`, `compare_periods`) are sent to the Claude Messages API.
2. If Claude replies with tool_use, the matching Python function runs and the result
   goes back as a tool_result (errors flagged with is_error so Claude can retry).
3. If Claude asks for several tools in one turn (parallel tool use), every call gets a tool_result
   with its matching `tool_use_id`, all in a single user message.
4. This repeats until Claude gives a final answer, up to a limit of 8 turns.
5. Token usage from every API call is summed and printed with an estimated cost.

## Tools

| Tool | What it does |
|---|---|
| `describe_dataset` | Columns, types, row count and 3 sample rows |
| `query_dataset` | Optional equality filter, optional group-by, one aggregation (sum/mean/min/max/count) |
| `compare_periods` | Sums a column in two periods and returns both totals, the change and the % change, optionally per group |

All tools live in `agent/tools.py` and are registered in one `TOOLS` table that both the agent loop and the
MCP server dispatch through. A test checks every schema has a function and every function has a schema.

## Evaluation

`python -m evals.run_evals` runs the agent on 10 questions with hand-checked answers from `data/flights.csv`
against the real API and prints a pass rate, the failures and the total token cost. An answer passes if it
contains the expected number (within 1%, so "7.5%" matches 7.47). The two % change questions also have to use
`compare_periods`, so a lucky guess doesn't count. Use `--model` to compare models on the same questions.

The eval isn't part of CI because it costs money and model output varies between runs. The grading logic
(`evals/checks.py`) is unit-tested.

## Cost tracking

Every response's `usage` (input and output tokens) is added up across the agent loop. `agent/usage.py`
turns the total into an estimated cost from a per-model price table, and `main.py` prints it after each answer:

    [claude-haiku-4-5] 3 API calls, 4210 input + 312 output tokens, est. cost $0.00577

(Example figures.) Most of the input tokens are the tool schemas and conversation history sent again on every
turn, which is why fewer turns matters more than shorter answers.

## MCP server

`mcp_server.py` exposes the same three tools over the Model Context Protocol, so Claude Desktop, Claude Code or
any other MCP client can query a CSV. The tool logic isn't duplicated: the server wraps the functions in
`agent/tools.py`. With MCP, the client's model does the reasoning instead of this repo's agent loop.

Claude Code:

    claude mcp add data-agent -- python mcp_server.py data/flights.csv

Claude Desktop (`claude_desktop_config.json`, use full paths):

    {
      "mcpServers": {
        "data-agent": {
          "command": "C:\\Users\\you\\claude-data-agent\\.venv\\Scripts\\python.exe",
          "args": ["C:\\Users\\you\\claude-data-agent\\mcp_server.py",
                   "C:\\Users\\you\\claude-data-agent\\data\\flights.csv"]
        }
      }
    }

Expected tool errors (unknown column, bad period) are raised as MCP `ToolError`s, so the client model sees the
real message and can retry. Any other exception would reach it only as "Error executing tool".

## Design decisions

- **Structured query tool instead of letting the model write code.** Give the model a predefined tool with structured parameters rather than allowing it to generate arbitrary code to perform actions. The model chooses what action to take, but the application controls how that action is performed, this reduces potential for unexpected behaviour.
- **Errors go back to the model, not up to the user.** 
If a tool fails, return the error to the model so it can reason about the failure and potentially recover. This is ideal because the model can learn from the failure and adjust its next action, users don't need to understand internal API or tool errors, temporary or recoverable failures don't necessarily terminate the conversation and there is separation of concerns (the application handles execution errors; the model handles reasoning about them)
- **Turn limit (MAX_TURNS = 8).**
Limit the number of times the model can be called within a single agent execution loop. This is ideal to control costs, prevent runaway loop calling, gives predictable execution and gives increased reliability since an agent can't continue indefinitely because of a poor decision or unexpected response.
- **Client injected into ask().**
Instead of having the agent create its own API client internally, pass the client into its ask() function. This is ideal since it allows testability (lets you pass in a fake client during tests), gives flexibility since you can use different clients without rewriting the agent and gives separation of concerns since the agent doesn't needs to manage API authentication or client creation
- **Tests never call the real API.**
Use mocked or fake clients in automated tests instead of making actual requests to the AI provider. This is ideal since the tests don't consume API credits, you can control the responses the model returns, there's no waiting for network requests or external services, tests won't fail because of API outages, rate limits, or network problems and tests can't accidentally execute real-world actions through connected tools.
- **Haiku as the default model, configurable via AGENT_MODEL.**
Use a smaller, cheaper model by default, but allow the model to be changed through an environment variable. This is ideal since smaller models are generally cheaper to run, often have lower response latency, you can switch models without modifying application code and development, testing, and production can use different configurations.
- **Percentages computed by a tool, not the model.**
`compare_periods` does the arithmetic in pandas and the system prompt tells Claude to use it for growth
questions. Models can slip on arithmetic, so every figure in the answer should come from code.
- **One tool table, two front ends.**
The agent loop and the MCP server both use `TOOLS` in `agent/tools.py`, so a new tool is written once.
- **Hand-written loop rather than the SDK's tool runner.**
Implement the agent's reasoning and tool-execution loop personally instead of relying on a framework or SDK that hides the process. This is ideal since you can see exactly how the agent works, you can decide when tools execute and how errors are handled, allows understanding of the underlying agent architecture, you can inspect every model response and tool result and you can implement your own turn limits, logging, validation, and error handling.

## Run it

    pip install -r requirements.txt
    # create .env containing one line: ANTHROPIC_API_KEY=sk-ant-...
    # (save it as UTF-8; PowerShell's `echo ... > .env` writes UTF-16, which python-dotenv can't read)
    python main.py data/flights.csv "your question"
    python -m pytest -q                 # offline tests, no API key needed
    python -m evals.run_evals           # real API, costs a few cents
    python mcp_server.py data/flights.csv   # MCP server over stdio