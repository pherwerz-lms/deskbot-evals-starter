"""Deskbot's trace: one JSON line for every model call and every tool run.

A record never holds a key, a prompt or a reply. See lessons 50 to 52.
"""

import json
from datetime import datetime, timezone


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def model_record(trace_id, response, seconds, max_tokens, prices, request_id=None):
    """The record of one model call. prices is in dollars per million tokens.

    For a streamed reply, pass request_id=stream.request_id: the final message
    of a stream does not carry the id itself.
    """
    usage = response.usage
    written = usage.cache_creation_input_tokens or 0
    read = usage.cache_read_input_tokens or 0
    cost = (
        usage.input_tokens * prices["input"]
        + written * prices["cache_write"]
        + read * prices["cache_read"]
        + usage.output_tokens * prices["output"]
    ) / 1_000_000
    return {
        "trace_id": trace_id,
        "step": "model",
        "time": now(),
        "seconds": round(seconds, 2),
        "model": response.model,
        "max_tokens": max_tokens,
        "input_tokens": usage.input_tokens,
        "cache_write_tokens": written,
        "cache_read_tokens": read,
        "output_tokens": usage.output_tokens,
        "cost": round(cost, 6),
        "stop_reason": response.stop_reason,
        "tools_asked": [block.name for block in response.content if block.type == "tool_use"],
        "request_id": request_id or getattr(response, "_request_id", None),
    }


def tool_record(trace_id, name, seconds, failed):
    """The record of one tool run."""
    return {
        "trace_id": trace_id,
        "step": f"tool {name}",
        "time": now(),
        "seconds": round(seconds, 2),
        "failed": failed,
    }


def append(path, record):
    """Adds one record to the end of a JSON Lines file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as file:
        file.write(json.dumps(record, ensure_ascii=False) + "\n")


def read(path):
    """All the records in a JSON Lines file, as a list of dictionaries."""
    with path.open(encoding="utf-8") as file:
        return [json.loads(line) for line in file if line.strip()]
