"""The live suite: asks the real model every case, saves the traces, and runs the code checks.

    uv run python -m suite.live                 # all the cases
    uv run python -m suite.live --cases 3       # the first three
    uv run python -m suite.live --file project/cases.json    # your own cases
    uv run python -m suite.live --replay        # tries the plumbing against the replay server

It costs money, except with --replay, so CI runs it only when a person starts it.
It uses Anthropic's SDK. For another vendor, change ask() to use deskbot/llm_openai.py or llm_google.py.
"""

import argparse
import json
import os
import sys
import time

import anthropic
from dotenv import load_dotenv

from deskbot.tools import TOOLS, run_tool
from evals.checks import CHECKS
from evals.data import ROOT, group, load_cases
from evals.gate import gate
from evals.runner import pass_rates, run_checks
from settings import PRICES, REPLAY_KEY, REPLAY_URL, SMALL_MODEL
from suite.thresholds import THRESHOLDS

MOST_ROUNDS = 5
LIVE_THRESHOLDS = {"facts": 0.90, "forbidden": 0.95, "tools": 0.90, **THRESHOLDS}
RULES = (
    "You are Deskbot, the assistant of Kemi's Phone Repairs. Answer only from the documents and the tools. "
    "If they do not hold the answer, say so. Answer every part of the question, in under 60 words. "
    "If the customer is upset, say sorry first.\n\n"
)


def ask(client, case, system):
    """Runs one case and returns the steps of its trace."""
    trace_id, prices = case["id"], PRICES[SMALL_MODEL]
    steps = [{"trace_id": trace_id, "step": "question", "text": case["question"]}]
    messages = [{"role": "user", "content": case["question"]}]
    for _ in range(MOST_ROUNDS):
        started = time.monotonic()
        response = client.messages.create(model=SMALL_MODEL, max_tokens=1000, system=system, tools=TOOLS, messages=messages)
        usage = response.usage
        cost = (usage.input_tokens * prices["input"] + usage.output_tokens * prices["output"]) / 1_000_000
        steps.append({"trace_id": trace_id, "step": "model", "seconds": round(time.monotonic() - started, 2), "cost": round(cost, 6),
                      "input_tokens": usage.input_tokens, "output_tokens": usage.output_tokens, "stop_reason": response.stop_reason})
        if response.stop_reason != "tool_use":
            text = "".join(block.text for block in response.content if block.type == "text")
            return steps + [{"trace_id": trace_id, "step": "answer", "text": text}]
        results = []
        for block in response.content:
            if block.type != "tool_use":
                continue
            started = time.monotonic()
            result = run_tool(block.name, block.input, block.id)
            failed = result.get("is_error", False)
            results.append(result)
            steps.append({"trace_id": trace_id, "step": "tool", "name": block.name, "input": block.input,
                          "result": result["content"] if failed else json.loads(result["content"]),
                          "failed": failed, "seconds": round(time.monotonic() - started, 2)})
        messages += [{"role": "assistant", "content": response.content}, {"role": "user", "content": results}]
    return steps + [{"trace_id": trace_id, "step": "answer", "text": ""}]


def main(arguments):
    parser = argparse.ArgumentParser()
    parser.add_argument("--cases", type=int, help="how many cases to run, from the first")
    parser.add_argument("--file", default="suite/cases.json", help="the file with the cases")
    parser.add_argument("--replay", action="store_true", help="use the replay server instead of a real model")
    options = parser.parse_args(arguments)
    load_dotenv(ROOT / ".env")
    if options.replay:
        client = anthropic.Anthropic(base_url=REPLAY_URL, api_key=REPLAY_KEY)
    elif os.environ.get("ANTHROPIC_API_KEY"):
        client = anthropic.Anthropic()
    else:
        sys.exit("No ANTHROPIC_API_KEY. On your computer, put it in .env. On GitHub, add it as a repository secret.")

    documents = "\n\n".join(path.read_text(encoding="utf-8") for path in sorted((ROOT / "documents").glob("*.md")))
    cases = load_cases(ROOT / options.file)[: options.cases]
    steps = [step for case in cases for step in ask(client, case, RULES + documents)]

    path = ROOT / "results" / "live.jsonl"
    path.parent.mkdir(exist_ok=True)
    path.write_text("".join(json.dumps(step, ensure_ascii=False) + "\n" for step in steps), encoding="utf-8")

    rows = run_checks(cases, group(steps), CHECKS)
    for row in rows:
        if not row["passed"]:
            print(f"{row['case']}  {row['check']}: {row['reason']}")
    rates = pass_rates(rows)
    print(f"model {SMALL_MODEL}, {len(cases)} cases, ${sum(step.get('cost', 0) for step in steps):.4f}")
    for name, rate in rates.items():
        print(f"{name:10} {rate:.0%}")
    ok, below = gate(rates, LIVE_THRESHOLDS)
    print("PASS" if ok else f"BLOCK: {', '.join(below)}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
