"""Tests of the tool loop, with a fake client. No network, no key, no cost."""

from deskbot.loop import run
from deskbot.tools import TOOLS
from tests.fakes import FakeClient, reply, text, tool_use

PRICES = {"input": 1.00, "output": 5.00, "cache_write": 1.25, "cache_read": 0.10}


def ask(client, **options):
    messages = [{"role": "user", "content": "Is KR-1187 ready?"}]
    return run(client, messages, TOOLS, "fake-model", PRICES, **options)


def test_an_answer_ends_the_loop():
    client = FakeClient(reply("end_turn", text("We open at 9.")))
    response = ask(client)
    assert response.content[0].text == "We open at 9."
    assert len(client.requests) == 1


def test_a_tool_result_is_sent_back():
    client = FakeClient(
        reply("tool_use", tool_use(1, "get_repair_status", {"ticket_id": "KR-1187"})),
        reply("end_turn", text("It is ready.")),
    )
    ask(client)
    result = client.requests[1]["messages"][-1]["content"][0]
    assert result["type"] == "tool_result"
    assert result["tool_use_id"] == "toolu_1"
    assert "ready" in result["content"]


def test_a_failed_tool_is_reported_to_the_model():
    client = FakeClient(
        reply("tool_use", tool_use(1, "get_repair_status", {"ticket_id": "KR-9999"})),
        reply("end_turn", text("I cannot find that ticket.")),
    )
    response = ask(client)
    result = client.requests[1]["messages"][-1]["content"][0]
    assert result["is_error"] is True
    assert response.stop_reason == "end_turn"


def test_the_round_limit_stops_the_loop():
    again = [reply("tool_use", tool_use(n, "get_repair_status", {"ticket_id": "KR-1187"})) for n in range(10)]
    client = FakeClient(*again)
    assert ask(client, max_rounds=3) is None
    assert len(client.requests) == 3
