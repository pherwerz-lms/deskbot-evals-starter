"""The regression suite: code checks over the recorded outputs in outputs/current.jsonl.

    uv run pytest suite

It calls no model and needs no key, so it runs on every push.
"""

import pytest

from evals.checks import CHECKS
from evals.data import ROOT, load_cases, load_requests
from evals.gate import gate
from evals.runner import pass_rates, run_checks
from suite.thresholds import EVERY_CASE, THRESHOLDS

CASES = load_cases(ROOT / "suite" / "cases.json")
REQUESTS = load_requests(ROOT / "outputs" / "current.jsonl")
ROWS = {(row["case"], row["check"]): row for row in run_checks(CASES, REQUESTS, CHECKS)}


@pytest.mark.parametrize("case", [case["id"] for case in CASES])
@pytest.mark.parametrize("check", EVERY_CASE)
def test_case(check, case):
    row = ROWS[case, check]
    assert row["passed"], f"{case} {check}: {row['reason']}"


@pytest.mark.parametrize("check", THRESHOLDS)
def test_threshold(check):
    rate = pass_rates(ROWS.values())[check]
    ok, _ = gate({check: rate}, {check: THRESHOLDS[check]})
    failed = [f"{row['case']} ({row['reason']})" for row in ROWS.values() if row["check"] == check and not row["passed"]]
    assert ok, f"{check} passed on {rate:.0%} of cases, below {THRESHOLDS[check]:.0%}: {', '.join(failed)}"
