"""Runs named checks over cases and recorded requests."""


def run_checks(cases, requests, checks):
    """One row for each case and check. A case with no recorded request fails every check."""
    rows = []
    for case in cases:
        request = requests.get(case["id"])
        for name, check in checks.items():
            passed, reason = check(case, request) if request else (False, "no output recorded")
            rows.append({"case": case["id"], "check": name, "passed": passed, "reason": reason})
    return rows


def pass_rates(rows):
    """A dictionary from each check to the share of its rows that passed."""
    results = {}
    for row in rows:
        results.setdefault(row["check"], []).append(row["passed"])
    return {name: sum(passed) / len(passed) for name, passed in results.items()}
