"""Prints traces for a person to read.

    uv run python -m evals.show data/practice/thirty.jsonl            # one line per request
    uv run python -m evals.show data/practice/thirty.jsonl t07 t12    # whole traces
"""

import json
import sys

from evals.data import load_requests


def show(request):
    lines = [f"{request['trace_id']}  {request['seconds']} s  ${request['cost']:.6f}"]
    for number, step in enumerate(request["steps"], start=1):
        if step["step"] == "question":
            lines.append(f"  {number}. customer: {step['text']}")
        elif step["step"] == "model":
            lines.append(f"  {number}. model: {step['stop_reason']}, {step['output_tokens']} tokens out, {step['seconds']} s")
        elif step["step"] == "tool":
            inputs = ", ".join(f"{key}={value}" for key, value in step["input"].items())
            lines.append(f"  {number}. tool: {step['name']}({inputs})")
            lines.append(f"       -> {'FAILED: ' if step['failed'] else ''}{json.dumps(step['result'], ensure_ascii=False)}")
        else:
            lines.append(f"  {number}. answer: {step['text']}")
    return "\n".join(lines)


def main(arguments):
    requests = load_requests(arguments[0])
    if len(arguments) == 1:
        for request in requests.values():
            tools = ", ".join(tool["name"] for tool in request["tools"]) or "no tool"
            print(f"{request['trace_id']}  [{tools}]  {request['question']}")
        return
    for trace_id in arguments[1:]:
        print(show(requests[trace_id]))
        print()


if __name__ == "__main__":
    main(sys.argv[1:])
