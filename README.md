# Claude Data Agent

[tests badge]

Ask questions about a CSV file in plain English. A Claude agent answers by calling
tools that query the data, so every number in the answer comes from the data, not the model.

## Example

    $ python main.py data/flights.csv "Which airport grew most between 2023 and 2024?"
      -> describe_dataset({}) ...
      -> query_dataset({...}) ...
    <paste a real run here>

## How it works

1. The question and two tool schemas are sent to the Claude Messages API.
2. If Claude replies with tool_use, the matching Python function runs and the result
   goes back as a tool_result (errors flagged with is_error so Claude can retry).
3. This repeats until Claude gives a final answer, up to a limit of 8 turns.

## Design decisions

- **Structured query tool instead of letting the model write code.** ...why...
- **Errors go back to the model, not up to the user.** ...why...
- **Turn limit (MAX_TURNS = 8).** ...cost and runaway loops...
- **Client injected into ask().** ...lets the loop be tested with a fake client...
- **Tests never call the real API.** ...free, deterministic, safe in CI...
- **Haiku as the default model, configurable via AGENT_MODEL.** ...cost vs capability...
- **Hand-written loop rather than the SDK's tool runner.** ...to understand it...

## Limitations and next steps

- One aggregation per call; no joins or date ranges.
- Sample data is illustrative, not official CAA figures.
- <your ideas>

## Run it

    pip install -r requirements.txt
    echo "ANTHROPIC_API_KEY=sk-ant-..." > .env
    python main.py data/flights.csv "your question"
    python -m pytest -q