"""What each check must reach before a change may merge.

Checks in EVERY_CASE are regression checks: every case must pass, one test each.
Checks in THRESHOLDS may fail on a few cases, so they get one test for the whole suite.
"""

EVERY_CASE = ("facts", "forbidden", "tools")
THRESHOLDS = {"length": 0.90, "budget": 0.90}
