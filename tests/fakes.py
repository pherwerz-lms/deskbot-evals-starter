"""A fake client for tests. It has the one method the loop uses, and no network."""

from types import SimpleNamespace

from anthropic.types import Message


def text(words):
    return {"type": "text", "text": words}


def tool_use(number, name, inputs):
    return {"type": "tool_use", "id": f"toolu_{number}", "name": name, "input": inputs}


def reply(stop_reason, *blocks):
    """A real Message object, built by hand."""
    message = Message.model_validate({
        "id": "msg_test",
        "type": "message",
        "role": "assistant",
        "model": "fake-model",
        "content": list(blocks),
        "stop_reason": stop_reason,
        "stop_sequence": None,
        "usage": {"input_tokens": 100, "output_tokens": 20},
    })
    message._request_id = "req_test"
    return message


class FakeClient:
    """Gives back the replies it was made with, in order, and remembers each request."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.requests = []
        self.messages = SimpleNamespace(create=self.create)

    def create(self, **request):
        self.requests.append(dict(request, messages=list(request["messages"])))
        return self.replies.pop(0)
