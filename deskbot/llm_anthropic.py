"""All of Deskbot's Anthropic code. The rest of the program calls ask()."""

from dataclasses import dataclass

import anthropic

from settings import REPLAY_KEY, REPLAY_URL, SMALL_MODEL


@dataclass
class Reply:
    text: str
    stop_reason: str
    input_tokens: int
    output_tokens: int


def make_client(replay=False):
    if replay:
        return anthropic.Anthropic(base_url=REPLAY_URL, api_key=REPLAY_KEY)
    return anthropic.Anthropic()


def ask(client, question, system="", max_tokens=300):
    request = {
        "model": SMALL_MODEL,
        "max_tokens": max_tokens,
        "messages": [{"role": "user", "content": question}],
    }
    if system:
        request["system"] = system
    response = client.messages.create(**request)
    text = "\n".join(block.text for block in response.content if block.type == "text")
    return Reply(
        text=text,
        stop_reason=response.stop_reason,
        input_tokens=response.usage.input_tokens,
        output_tokens=response.usage.output_tokens,
    )


def ask_stream(client, question, on_text, system="", max_tokens=300):
    """Like ask(), but calls on_text(piece) for each piece of text as it arrives."""
    request = {
        "model": SMALL_MODEL,
        "max_tokens": max_tokens,
        "messages": [{"role": "user", "content": question}],
    }
    if system:
        request["system"] = system
    with client.messages.stream(**request) as stream:
        for piece in stream.text_stream:
            on_text(piece)
        response = stream.get_final_message()
    text = "\n".join(block.text for block in response.content if block.type == "text")
    return Reply(
        text=text,
        stop_reason=response.stop_reason,
        input_tokens=response.usage.input_tokens,
        output_tokens=response.usage.output_tokens,
    )
