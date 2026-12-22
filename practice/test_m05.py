"""Module 5 practice: the code checks over thirty recorded answers of version 1.

    uv run pytest practice/test_m05.py -q --tb=line

One test for each case and check: 30 cases x 5 checks. Some should fail. That is the point.
"""

import pytest

from evals.checks import CHECKS
from evals.data import ROOT, load_cases, load_requests

CASES = load_cases(ROOT / "data" / "practice" / "cases.json")
REQUESTS = load_requests(ROOT / "data" / "practice" / "thirty.jsonl")


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["id"])
@pytest.mark.parametrize("check", CHECKS)
def test_answer(check, case):
    passed, reason = CHECKS[check](case, REQUESTS[case["id"]])
    assert passed, reason
