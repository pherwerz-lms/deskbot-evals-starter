"""Reads recorded traces and groups their steps into one record per request."""

import json
from pathlib import Path

ROOT = Path(__file__).parent.parent


def read_lines(path):
    """The records of a JSON Lines file, in order."""
    with Path(path).open(encoding="utf-8") as file:
        return [json.loads(line) for line in file if line.strip()]


def group(records):
    """A dictionary from each trace id to one request, with its steps in order."""
    requests = {}
    for record in records:
        request = requests.setdefault(record["trace_id"], {
            "trace_id": record["trace_id"], "question": "", "answer": "", "stop_reason": None,
            "tools": [], "steps": [], "cost": 0, "seconds": 0,
        })
        request["steps"].append(record)
        request["cost"] = round(request["cost"] + record.get("cost", 0), 6)
        request["seconds"] = round(request["seconds"] + record.get("seconds", 0), 2)
        if record["step"] == "question":
            request["question"] = record["text"]
        elif record["step"] == "answer":
            request["answer"] = record["text"]
        elif record["step"] == "model":
            request["stop_reason"] = record["stop_reason"]
        elif record["step"] == "tool":
            request["tools"].append({key: record[key] for key in ("name", "input", "result", "failed")})
    return requests


def load_requests(path):
    return group(read_lines(path))


def load_version(name):
    """The 150 recorded requests of "v1", "candidate-a", "candidate-b" or "candidate-c"."""
    return load_requests(ROOT / "data" / f"{name}.jsonl")


def load_cases(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))
