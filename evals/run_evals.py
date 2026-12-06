"""Run the agent on questions with known answers and print a pass rate.

This calls the real API (it costs a little), so it is not part of pytest/CI. Run it by hand:
    python -m evals.run_evals
    python -m evals.run_evals --model claude-haiku-5-5
"""
import argparse
import time

from dotenv import load_dotenv

load_dotenv()

import anthropic # noqa: E402
import pandas as pd # noqa: E402

from agent.agent import DEFAULT_MODEL, run # noqa: E402
from agent.usage import Usage # noqa: E402
from evals.checks import contains_number # noqa: E402

DATA = "data/flights.csv"

# Expected answers were worked out by hand from data/flights.csv and checked with pandas.
# expect_tool is optional: if set, the eval also checks the agent used that tool (not just got lucky).
CASES = [
    {"q": "How many passengers were there in total across all years?", "expected": 18_340_000},
    {"q": "How many passengers did Belfast International handle in 2024?", "expected": 6_700_000},
    {"q": "How many rows are in the dataset?", "expected": 10},
    {"q": "How many passengers did George Best Belfast City handle in 2023?", "expected": 2_450_000},
    {"q": "What was the total number of passengers in 2024?", "expected": 9_500_000},
    {"q": "What is the largest passenger count in any single row?", "expected": 4_500_000},
    {"q": "What was the average passenger count for international routes?", "expected": 2_362_500},
    {"q": "How many domestic passengers were there in 2024?", "expected": 4_550_000},
    {"q": "By what percentage did total passengers change from 2023 to 2024?", "expected": 7.47,
     "expect_tool": "compare_periods"},
    {"q": "What was City of Derry's percentage growth in passengers from 2023 to 2024?", "expected": 5.26,
     "expect_tool": "compare_periods"},
]

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--model", default=DEFAULT_MODEL)
    args = parser.parse_args()

    client = anthropic.Anthropic()
    df = pd.read_csv(DATA)
    total = Usage()
    passed = 0
    start = time.time()

    for i, case in enumerate(CASES, 1):
        result = run(client, df, case["q"], model=args.model)
        number_ok = contains_number(result.answer, case["expected"])
        tool_ok = case.get("expect_tool") is None or case["expect_tool"] in result.tool_calls
        ok = number_ok and tool_ok
        passed += ok

        total.input_tokens += result.usage.input_tokens
        total.output_tokens += result.usage.output_tokens
        total.api_calls += result.usage.api_calls

        print(f"{'PASS' if ok else 'FAIL'}  {i:>2}. {case['q']}")
        if not ok:
            reason = "wrong or missing number" if not number_ok else f"didn't call {case['expect_tool']}"
            print(f"        expected {case['expected']} ({reason}); tools used: {result.tool_calls}")
            print(f"        answer: {result.answer[:300]!r}")

    print(f"\nPass rate: {passed}/{len(CASES)} ({passed / len(CASES):.0%}) with {args.model} "
          f"in {time.time() - start:.1f}s")
    print(f"Total: {total.summary(args.model)}")

if __name__ == "__main__":
    main()