"""All of Deskbot's OpenAI code. The rest of the program calls ask()."""

from dataclasses import dataclass

import openai

from settings import REPLAY_KEY, REPLAY_URL, SMALL_MODEL


@dataclass
class Reply:
    text: str
    stop_reason: str
    input_tokens: int
    output_tokens: int


def make_client(replay=False):
    if replay:
        return openai.OpenAI(base_url=REPLAY_URL + "/v1", api_key=REPLAY_KEY)
    return openai.OpenAI()


def ask(client, question, system="", max_tokens=300):
    response = client.responses.create(
        model=SMALL_MODEL,
        max_output_tokens=max_tokens,
        instructions=system,
        input=question,
    )
    # Use Anthropic's names for the ending, so the rest of the program
    # sees the same values whichever vendor is underneath.
    cut = response.status == "incomplete" and response.incomplete_details.reason == "max_output_tokens"
    return Reply(
        text=response.output_text,
        stop_reason="max_tokens" if cut else "end_turn",
        input_tokens=response.usage.input_tokens,
        output_tokens=response.usage.output_tokens,
    )
