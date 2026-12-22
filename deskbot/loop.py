"""The bounded tool loop of lesson 31, with a place to send trace records."""

import time

from deskbot import trace
from deskbot.tools import run_tool

SYSTEM = "You are Deskbot, the assistant of Kemi's Phone Repairs. Use the tools to answer."


def run(client, messages, tools, model, prices, trace_id="", on_record=None, max_rounds=5, max_tokens=500):
    """Returns the final response, or None if the round limit was reached.

    on_record, if given, is called with one record for each model call and tool run.
    """
    def note(record):
        if on_record:
            on_record(record)

    for _ in range(max_rounds):
        start = time.perf_counter()
        response = client.messages.create(
            model=model, max_tokens=max_tokens, system=SYSTEM, tools=tools, messages=messages,
        )
        note(trace.model_record(trace_id, response, time.perf_counter() - start, max_tokens, prices))
        if response.stop_reason != "tool_use":
            return response
        messages.append({"role": "assistant", "content": response.content})
        results = []
        for block in response.content:
            if block.type == "tool_use":
                start = time.perf_counter()
                result = run_tool(block.name, block.input, block.id)
                failed = result.get("is_error", False)
                note(trace.tool_record(trace_id, block.name, time.perf_counter() - start, failed))
                results.append(result)
        messages.append({"role": "user", "content": results})
    return None
