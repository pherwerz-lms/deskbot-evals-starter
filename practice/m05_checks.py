"""Module 5 practice: the same checks as test_m05.py, as a short report.

    uv run python -m practice.m05_checks
"""

from evals.checks import CHECKS
from evals.data import ROOT, load_cases, load_requests
from evals.runner import pass_rates, run_checks

cases = load_cases(ROOT / "data" / "practice" / "cases.json")
requests = load_requests(ROOT / "data" / "practice" / "thirty.jsonl")
rows = run_checks(cases, requests, CHECKS)

for row in rows:
    if not row["passed"]:
        print(f"{row['case']}  {row['check']:9}  {row['reason']}")
print()
for name, rate in pass_rates(rows).items():
    failures = sum(row["check"] == name and not row["passed"] for row in rows)
    print(f"{name:9}  {rate:6.1%}  {failures} failed")
