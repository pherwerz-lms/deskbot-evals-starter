"""Module 9 practice: puts a new version's recorded outputs in place of the current ones.

    uv run python -m practice.m09_candidate

Run it on a branch, then commit outputs/current.jsonl. To undo it: git checkout main -- outputs/current.jsonl
"""

import shutil

from evals.data import ROOT

shutil.copyfile(ROOT / "data" / "practice" / "candidate.jsonl", ROOT / "outputs" / "current.jsonl")
print("outputs/current.jsonl now holds the candidate's 24 answers.")
