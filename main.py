"""Command-line entry point: python main.py data/flights.csv "Which airport had the most passengers?" """
import sys

from dotenv import load_dotenv

load_dotenv()  # must run before importing agent, which reads AGENT_MODEL at import time

import anthropic  # noqa: E402
import pandas as pd  # noqa: E402

from agent.agent import DEFAULT_MODEL, run   # noqa: E402

if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit('Usage: python main.py <file.csv> "<question>"')
    df = pd.read_csv(sys.argv[1])
    result = run(anthropic.Anthropic(), df, sys.argv[2], verbose=True)
    print(result.answer)
    print(f"\n[{DEFAULT_MODEL}] {result.usage.summary(DEFAULT_MODEL)}")