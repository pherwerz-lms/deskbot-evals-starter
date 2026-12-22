"""Module 6 practice: a judge marks twelve recorded answers for faithfulness.

Start the replay server in one terminal:   uv run python -m replay
Then run this in another:                  uv run python -m practice.m06_judge

With --live it asks the real small model instead. That needs your key and costs well under a cent.
"""

import json
import sys
from collections import Counter

import anthropic
from dotenv import load_dotenv

from evals.data import ROOT, read_lines
from evals.judge import FAITHFUL, judge
from settings import REPLAY_KEY, REPLAY_URL

if "--live" in sys.argv:
    load_dotenv(ROOT / ".env")
    client = anthropic.Anthropic()
else:
    client = anthropic.Anthropic(base_url=REPLAY_URL, api_key=REPLAY_KEY)

counts = Counter()
for item in read_lines(ROOT / "data" / "practice" / "twelve.jsonl"):
    document = (ROOT / "documents" / item["document"]).read_text(encoding="utf-8")
    verdict, text, _ = judge(client, FAITHFUL, item["question"], document, item["answer"])
    counts[verdict or "unreadable"] += 1
    reason = json.loads(text)["reason"] if verdict else text
    print(f"{item['id']}  {verdict or 'unreadable':8}  {reason}")

print()
for name in ("pass", "fail", "unknown", "unreadable"):
    print(f"{name:10} {counts[name]}")
