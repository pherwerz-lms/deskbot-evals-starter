"""All of Deskbot's Google code. The rest of the program calls ask()."""

from dataclasses import dataclass

from google import genai
from google.genai import types

from settings import REPLAY_KEY, REPLAY_URL, SMALL_MODEL


@dataclass
class Reply:
    text: str
    stop_reason: str
    input_tokens: int
    output_tokens: int


def make_client(replay=False):
    if replay:
        return genai.Client(api_key=REPLAY_KEY, http_options=types.HttpOptions(base_url=REPLAY_URL))
    return genai.Client()


def ask(client, question, system="", max_tokens=300):
    interaction = client.interactions.create(
        model=SMALL_MODEL,
        system_instruction=system,
        input=question,
        generation_config={"max_output_tokens": max_tokens},
    )
    usage = interaction.usage
    return Reply(
        text=interaction.output_text,
        stop_reason="max_tokens" if interaction.status == "incomplete" else "end_turn",
        input_tokens=usage.total_input_tokens,
        # Google counts thinking separately; add it, as the other two do.
        output_tokens=usage.total_output_tokens + (usage.total_thought_tokens or 0),
    )
