"""The replay server: a stand-in for a model API that runs on your own computer.

It answers the real SDKs with replies stored in the recordings folder, so
practice costs nothing, needs no key and gives the same answer every time.
It uses only Python's standard library.

    uv run python -m replay              # listens on http://127.0.0.1:8765
    uv run python -m replay --port 9000

It answers:

    POST /v1/messages                  Anthropic's Messages API, plain or streamed
    POST /v1/messages/count_tokens     Anthropic's token counter
    POST /v1/messages/batches          Anthropic's batches (they finish at once)
    GET  /v1/messages/batches/<id>     ... and their results
    POST /v1/responses                 OpenAI's Responses API, plain replies only
    POST /v1/interactions              Google's Interactions API, plain replies only
    POST /replay/reset                 empties the cache and forgets the batches

It is not a model. It looks up the first user message of the request in the
recordings, picks the reply for this turn, and fills in the usage counts by
its own simple rule (see count_text below). Questions it has no recording for
get one fixed reply that says so.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import math
import re
import struct
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from settings import LARGE_MODELS

RECORDINGS = Path(__file__).parent / "recordings"
REPLAY_KEY = "replay-key"
# A made-up name that the server treats as a model that was switched off.
RETIRED_MODEL = "example-model-1"
DEFAULT_EFFORT = "medium"
# The smallest prompt start a cache will store. 512 tokens is the minimum
# Anthropic gives for its small model; other models need more.
CACHE_MINIMUM = 512
CACHE_SECONDS = 5 * 60

NOT_RECORDED = (
    "This is the replay server. It has no recording for this question, so it "
    "always gives this same reply. Practice scripts get recorded replies; ask "
    "your own questions with a live call."
)


# ---------------------------------------------------------------- counting


def count_text(text: str) -> int:
    """The replay server's token count for a piece of text.

    One token for every four characters, rounded up. A real model's tokeniser
    gives different numbers; this rule only makes the counts steady.
    """
    return math.ceil(len(text) / 4)


def image_size(data: bytes) -> tuple[int, int] | None:
    """Width and height of a PNG or JPEG, read from its header."""
    if data[:8] == b"\x89PNG\r\n\x1a\n" and len(data) >= 24:
        width, height = struct.unpack(">II", data[16:24])
        return width, height
    if data[:2] == b"\xff\xd8":
        at = 2
        while at + 9 < len(data):
            if data[at] != 0xFF:
                at += 1
                continue
            marker = data[at + 1]
            length = struct.unpack(">H", data[at + 2 : at + 4])[0]
            if marker in (0xC0, 0xC1, 0xC2):
                height, width = struct.unpack(">HH", data[at + 5 : at + 9])
                return width, height
            at += 2 + length
    return None


def count_block(block) -> int:
    if isinstance(block, str):
        return count_text(block)
    kind = block.get("type")
    if kind == "text":
        return count_text(block.get("text", ""))
    if kind == "image":
        source = block.get("source", {})
        if source.get("type") == "base64":
            size = image_size(base64.b64decode(source.get("data", "")))
            if size:
                width, height = size
                # Anthropic's rule: one token per 28 by 28 pixel square.
                return math.ceil(width / 28) * math.ceil(height / 28)
        return 1000
    if kind == "document":
        source = block.get("source", {})
        if source.get("type") == "text":
            return count_text(source.get("data", ""))
        if source.get("type") == "base64":
            pdf = base64.b64decode(source.get("data", ""))
            pages = max(1, len(re.findall(rb"/Type\s*/Page[^s]", pdf)))
            return 1500 * pages
        return 1500
    if kind == "tool_use":
        return count_text(block.get("name", "")) + count_text(
            json.dumps(block.get("input", {}))
        )
    if kind == "tool_result":
        content = block.get("content", "")
        if isinstance(content, list):
            return 3 + sum(count_block(part) for part in content)
        return 3 + count_text(str(content))
    return 0


def content_tokens(content) -> int:
    if isinstance(content, str):
        return count_text(content)
    return sum(count_block(block) for block in content)


def prompt_pieces(body: dict) -> list[tuple[int, bool]]:
    """The prompt in the order a cache reads it: tools, system, messages.

    Each piece is (tokens, ends with a cache breakpoint).
    """
    pieces: list[tuple[int, bool]] = [(3, False)]
    for tool in body.get("tools", []) or []:
        plain = {key: value for key, value in tool.items() if key != "cache_control"}
        pieces.append((count_text(json.dumps(plain)), "cache_control" in tool))
    system = body.get("system")
    if isinstance(system, str):
        pieces.append((count_text(system), False))
    elif isinstance(system, list):
        for block in system:
            pieces.append((count_block(block), "cache_control" in block))
    for message in body.get("messages", []):
        pieces.append((3, False))
        content = message.get("content", "")
        if isinstance(content, str):
            pieces.append((count_text(content), False))
        else:
            for block in content:
                pieces.append((count_block(block), "cache_control" in block))
    return pieces


def input_tokens(body: dict) -> int:
    return sum(tokens for tokens, _ in prompt_pieces(body))


# ---------------------------------------------------------------- caching


class Cache:
    """Prompt starts that were written to the cache, and when they expire."""

    def __init__(self) -> None:
        self.entries: dict[str, float] = {}
        self.lock = threading.Lock()

    def use(self, body: dict) -> tuple[int, int, int]:
        """Returns (uncached input, cache write, cache read) for a request."""
        pieces = prompt_pieces(body)
        total = sum(tokens for tokens, _ in pieces)
        ends = [index for index, (_, marked) in enumerate(pieces) if marked]
        if body.get("cache_control"):
            # Automatic caching: the breakpoint goes on the last block.
            ends.append(len(pieces) - 1)
        if not ends:
            return total, 0, 0
        now = time.monotonic()
        read = write = 0
        with self.lock:
            for end in sorted(set(ends)):
                length = sum(tokens for tokens, _ in pieces[: end + 1])
                if length < CACHE_MINIMUM:
                    continue
                key = hashlib.sha256(prefix_key(body, end, pieces).encode()).hexdigest()
                if self.entries.get(key, 0) > now:
                    read = length
                    write = 0
                else:
                    write = length - read
                self.entries[key] = now + CACHE_SECONDS
        return total - read - write, write, read


def prefix_key(body: dict, end: int, pieces) -> str:
    """A fingerprint of the prompt up to and including piece number end."""
    flat: list[str] = ["start"]
    for tool in body.get("tools", []) or []:
        flat.append(json.dumps(tool, sort_keys=True))
    system = body.get("system")
    if isinstance(system, str):
        flat.append(system)
    elif isinstance(system, list):
        flat.extend(json.dumps(block, sort_keys=True) for block in system)
    for message in body.get("messages", []):
        flat.append("role:" + message.get("role", ""))
        content = message.get("content", "")
        if isinstance(content, str):
            flat.append(content)
        else:
            flat.extend(json.dumps(block, sort_keys=True) for block in content)
    return "\x00".join(flat[: end + 1])


# ---------------------------------------------------------------- recordings


def normal(text: str) -> str:
    return " ".join(text.split()).casefold()


def first_user_text(messages: list) -> str:
    for message in messages:
        if message.get("role") != "user":
            continue
        content = message.get("content", "")
        if isinstance(content, str):
            return content
        return " ".join(
            block.get("text", "") for block in content if block.get("type") == "text"
        )
    return ""


def load_recordings() -> dict[str, dict]:
    found: dict[str, dict] = {}
    for path in sorted(RECORDINGS.glob("*.json")):
        for recording in json.loads(path.read_text(encoding="utf-8")):
            found[normal(recording["first_user"])] = recording
    return found


def chunks_of(text: str, words: int = 4) -> list[str]:
    """Splits text into stream pieces of a few words each."""
    parts = re.findall(r"\s*\S+", text)
    return ["".join(parts[at : at + words]) for at in range(0, len(parts), words)]


# ---------------------------------------------------------------- replies



def blocks_of(message: dict) -> list:
    content = message.get("content", "")
    return content if isinstance(content, list) else []


def tool_problem(messages: list) -> str | None:
    """Every tool_use must be answered in the very next user message, results first.

    The wording is the replay server's own, in the shape of the real error."""
    for number, message in enumerate(messages):
        if message.get("role") != "assistant":
            continue
        asked = [b.get("id") for b in blocks_of(message) if b.get("type") == "tool_use"]
        if not asked:
            continue
        following = messages[number + 1] if number + 1 < len(messages) else {}
        blocks = blocks_of(following)
        answered = [b.get("tool_use_id") for b in blocks if b.get("type") == "tool_result"]
        missing = [tool_id for tool_id in asked if tool_id not in answered]
        if missing:
            return (
                f"messages.{number + 1}: tool_use ids were found without tool_result blocks "
                f"immediately after: {', '.join(missing)}. Each tool_use block must have a "
                "corresponding tool_result block in the next message."
            )
        kinds = [b.get("type") for b in blocks]
        last_result = max(i for i, kind in enumerate(kinds) if kind == "tool_result")
        if "text" in kinds[:last_result]:
            return f"messages.{number + 1}: tool_result blocks must come before any text in the message."
    return None


class Replay:
    def __init__(self) -> None:
        self.recordings = load_recordings()
        self.cache = Cache()
        self.batches: dict[str, list[dict]] = {}
        self.lock = threading.Lock()

    def reset(self) -> None:
        """Empties the cache and forgets the batches, as after a restart."""
        with self.cache.lock:
            self.cache.entries.clear()
        with self.lock:
            self.batches.clear()

    def find(self, messages: list) -> tuple[dict, dict]:
        """The recording for a request, and the reply for this turn."""
        recording = self.recordings.get(normal(first_user_text(messages)))
        turn = sum(1 for message in messages if message.get("role") == "assistant")
        if recording is None:
            return {}, {"id": "rp_none", "content": [{"type": "text", "text": NOT_RECORDED}]}
        replies = recording["replies"]
        return recording, replies[min(turn, len(replies) - 1)]

    def message(self, body: dict) -> tuple[dict, dict]:
        """Builds a Messages API reply. Returns (message, the recorded reply)."""
        _, reply = self.find(body.get("messages", []))
        effort = (body.get("output_config") or {}).get("effort") or DEFAULT_EFFORT
        thinking = reply.get("thinking_tokens", {}).get(effort, 0)
        if "large_model" in reply and body.get("model") in LARGE_MODELS.values():
            reply = dict(reply, **reply["large_model"])
        limit = body["max_tokens"]
        stop = reply.get("stop_reason", "end_turn")
        content: list[dict] = []
        spent = 0
        if thinking:
            spent = min(thinking, limit)
            content.append(
                {"type": "thinking", "thinking": "", "signature": "replay-" + reply["id"]}
            )
        number = 0
        for block in reply["content"]:
            if spent >= limit:
                stop = "max_tokens"
                break
            if block["type"] == "text":
                text = block["text"]
                tokens = block.get("tokens", count_text(text))
                room = limit - spent
                if tokens > room:
                    text = text[: room * 4].rstrip()
                    tokens = room
                    stop = "max_tokens"
                content.append({"type": "text", "text": text})
                spent += tokens
            elif block["type"] == "tool_use":
                number += 1
                content.append(
                    {
                        "type": "tool_use",
                        "id": f"toolu_{reply['id']}_{number}",
                        "name": block["name"],
                        "input": block["input"],
                    }
                )
                spent += count_block(block)
        if stop == "max_tokens":
            spent = limit
        uncached, written, read = self.cache.use(body)
        message = {
            "id": "msg_" + reply["id"],
            "type": "message",
            "role": "assistant",
            "model": body.get("model", "replay"),
            "content": content,
            "stop_reason": stop,
            "stop_sequence": None,
            "stop_details": reply.get("stop_details") if stop == "refusal" else None,
            "usage": {
                "input_tokens": uncached,
                "cache_creation_input_tokens": written,
                "cache_read_input_tokens": read,
                "cache_creation": {
                    "ephemeral_5m_input_tokens": written,
                    "ephemeral_1h_input_tokens": 0,
                },
                "output_tokens": spent,
                "output_tokens_details": {"thinking_tokens": min(thinking, limit)},
                "service_tier": "standard",
            },
        }
        return message, reply


# ---------------------------------------------------------------- HTTP


def error_body(kind: str, message: str) -> dict:
    return {"type": "error", "error": {"type": kind, "message": message}}


class Handler(BaseHTTPRequestHandler):
    replay: Replay
    server_version = "replay/1"
    protocol_version = "HTTP/1.1"

    # Quieter than the default: one line per request, written by note().
    def log_message(self, format, *args):  # noqa: A002
        pass

    def note(self, status: int, detail: str = "") -> None:
        retry = self.headers.get("x-stainless-retry-count", "0")
        attempt = int(retry) + 1 if retry.isdigit() else 1
        line = f"{time.strftime('%H:%M:%S')}  {self.command} {self.path}  attempt {attempt}  -> {status}"
        print(line + (f"  {detail}" if detail else ""), flush=True)

    def send_json(self, status: int, body: dict, headers: dict | None = None) -> None:
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(data)))
        for key, value in (headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(data)

    def read_body(self) -> dict | None:
        length = int(self.headers.get("content-length", "0") or 0)
        raw = self.rfile.read(length) if length else b""
        try:
            return json.loads(raw or b"{}")
        except json.JSONDecodeError:
            self.send_json(400, error_body("invalid_request_error", "The body is not valid JSON."))
            self.note(400, "invalid_request_error: body is not JSON")
            return None

    def sent_key(self) -> str | None:
        """The key, from x-api-key or from an Authorization: Bearer header."""
        key = self.headers.get("x-api-key") or self.headers.get("x-goog-api-key")
        if key:
            return key.strip()
        auth = self.headers.get("authorization", "")
        return auth.removeprefix("Bearer ").strip() or None

    def key_problem(self, key: str | None) -> str | None:
        if not key:
            return "No API key was sent."
        if key.startswith(("sk-ant-", "sk-proj-", "AIza")):
            return (
                "This looks like a real API key. The replay server never needs one: "
                "use the key replay-key."
            )
        if key != REPLAY_KEY:
            return "invalid x-api-key"
        return None

    # --- routing

    def do_GET(self) -> None:  # noqa: N802
        match = re.fullmatch(r"/v1/messages/batches/([\w-]+)(/results)?", self.path)
        if match and match.group(1) in self.replay.batches:
            self.batch_get(match.group(1), bool(match.group(2)))
            return
        self.send_json(404, error_body("not_found_error", f"Nothing at {self.path}."))
        self.note(404, "not_found_error")

    def do_POST(self) -> None:  # noqa: N802
        path = self.path.split("?")[0]
        if path == "/replay/reset":
            # Not part of any vendor's API. A practice script calls it first,
            # so that it prints the same numbers however often it is run.
            self.read_body()
            self.replay.reset()
            self.send_json(200, {"reset": True})
            self.note(200, "reset: the cache and the batches are empty")
            return
        if path in ("/v1/messages", "/v1/messages/count_tokens", "/v1/messages/batches"):
            problem = self.key_problem(self.sent_key())
            if problem:
                self.read_body()
                self.send_json(401, error_body("authentication_error", problem))
                self.note(401, "authentication_error: " + problem)
                return
            body = self.read_body()
            if body is None:
                return
            if path == "/v1/messages":
                self.messages(body)
            elif path == "/v1/messages/count_tokens":
                self.send_json(200, {"input_tokens": input_tokens(body)})
                self.note(200, "count_tokens")
            else:
                self.batch_create(body)
            return
        if path == "/v1/responses":
            self.openai_responses()
            return
        if path in ("/v1/interactions", "/v1beta/interactions"):
            self.google_interactions()
            return
        self.read_body()
        self.send_json(404, error_body("not_found_error", f"Nothing at {self.path}."))
        self.note(404, "not_found_error")

    # --- Anthropic Messages

    def invalid(self, body: dict) -> str | None:
        for name in ("model", "max_tokens", "messages"):
            if name not in body:
                return f"{name}: Field required"
        if "temperature" in body or "top_p" in body or "top_k" in body:
            return "temperature, top_p and top_k are not accepted in this API version."
        if not body["messages"]:
            return "messages: at least one message is required"
        if body["messages"][-1].get("role") == "assistant":
            return "This model does not support assistant message prefill."
        if not isinstance(body["max_tokens"], int) or body["max_tokens"] < 1:
            return "max_tokens: must be a whole number of at least 1"
        return tool_problem(body["messages"])

    def messages(self, body: dict) -> None:
        problem = self.invalid(body)
        if problem:
            self.send_json(400, error_body("invalid_request_error", problem))
            self.note(400, "invalid_request_error: " + problem)
            return
        if body["model"] == RETIRED_MODEL:
            self.send_json(404, error_body("not_found_error", f"model: {body['model']}"))
            self.note(404, "not_found_error (a retired model)")
            return
        message, reply = self.replay.message(body)
        retry = self.headers.get("x-stainless-retry-count", "0")
        attempt = int(retry) if retry.isdigit() else 0
        failures = reply.get("fail", [])
        if attempt < len(failures):
            failure = failures[attempt]
            if failure.get("delay"):
                time.sleep(failure["delay"])
                return self.quiet_close(failure)
            headers = {"request-id": f"req_{reply['id']}_fail{attempt + 1}"}
            if "retry_after" in failure:
                headers["retry-after"] = str(failure["retry_after"])
            self.send_json(
                failure["status"],
                error_body(failure["type"], failure["message"]),
                headers,
            )
            self.note(failure["status"], failure["type"])
            return
        if reply.get("delay"):
            time.sleep(reply["delay"])
        headers = {"request-id": "req_" + reply["id"]}
        if body.get("stream"):
            self.stream(message, reply, headers)
        else:
            if reply.get("pause"):
                # Without streaming, the whole reply arrives at the end.
                pieces = sum(len(chunks_of(b["text"])) for b in message["content"] if b["type"] == "text")
                time.sleep(reply["pause"] * pieces)
            self.send_json(200, message, headers)
            self.note(200, f"{message['stop_reason']}  ({reply['id']})")

    def quiet_close(self, failure: dict) -> None:
        """For a timeout: the client has given up; answer if it is still there."""
        try:
            self.send_json(
                failure.get("status", 200),
                error_body(failure.get("type", "api_error"), failure.get("message", "")),
            )
        except OSError:
            pass
        self.note(0, "client gave up waiting (timeout)")

    def event(self, name: str, data: dict) -> None:
        payload = f"event: {name}\ndata: {json.dumps(data)}\n\n".encode()
        self.wfile.write(f"{len(payload):x}\r\n".encode() + payload + b"\r\n")
        self.wfile.flush()

    def stream(self, message: dict, reply: dict, headers: dict) -> None:
        self.send_response(200)
        self.send_header("content-type", "text/event-stream")
        self.send_header("cache-control", "no-cache")
        self.send_header("transfer-encoding", "chunked")
        for key, value in headers.items():
            self.send_header(key, value)
        self.end_headers()
        usage = dict(message["usage"])
        start = dict(message, content=[], stop_reason=None, stop_sequence=None)
        start["usage"] = dict(usage, output_tokens=1)
        self.event("message_start", {"type": "message_start", "message": start})
        self.event("ping", {"type": "ping"})
        break_after = reply.get("break_after")
        sent = 0
        pause = reply.get("pause", 0.0)
        for index, block in enumerate(message["content"]):
            if block["type"] == "text":
                self.event(
                    "content_block_start",
                    {"type": "content_block_start", "index": index, "content_block": {"type": "text", "text": ""}},
                )
                for piece in reply.get("chunks") or chunks_of(block["text"]):
                    if break_after is not None and sent >= break_after:
                        if reply.get("break_mode") != "reset":
                            self.wfile.write(b"0\r\n\r\n")  # end of body, mid-message
                        self.wfile.flush()
                        self.close_connection = True
                        self.note(200, f"stream broken after {sent} text events  ({reply['id']})")
                        return
                    if pause:
                        time.sleep(pause)
                    self.event(
                        "content_block_delta",
                        {"type": "content_block_delta", "index": index, "delta": {"type": "text_delta", "text": piece}},
                    )
                    sent += 1
            elif block["type"] == "thinking":
                self.event(
                    "content_block_start",
                    {"type": "content_block_start", "index": index, "content_block": {"type": "thinking", "thinking": "", "signature": ""}},
                )
                self.event(
                    "content_block_delta",
                    {"type": "content_block_delta", "index": index, "delta": {"type": "signature_delta", "signature": block["signature"]}},
                )
            elif block["type"] == "tool_use":
                self.event(
                    "content_block_start",
                    {"type": "content_block_start", "index": index, "content_block": dict(block, input={})},
                )
                self.event(
                    "content_block_delta",
                    {"type": "content_block_delta", "index": index, "delta": {"type": "input_json_delta", "partial_json": json.dumps(block["input"])}},
                )
            self.event("content_block_stop", {"type": "content_block_stop", "index": index})
        self.event(
            "message_delta",
            {
                "type": "message_delta",
                "delta": {"stop_reason": message["stop_reason"], "stop_sequence": None},
                "usage": {"output_tokens": usage["output_tokens"]},
            },
        )
        self.event("message_stop", {"type": "message_stop"})
        self.wfile.write(b"0\r\n\r\n")
        self.wfile.flush()
        self.note(200, f"streamed {sent} text events, {message['stop_reason']}  ({reply['id']})")

    # --- Anthropic batches

    def batch_create(self, body: dict) -> None:
        results = []
        for request in body.get("requests", []):
            message, _ = self.replay.message(request["params"])
            results.append(
                {"custom_id": request["custom_id"], "result": {"type": "succeeded", "message": message}}
            )
        with self.replay.lock:
            batch_id = f"msgbatch_replay_{len(self.replay.batches) + 1:03d}"
            self.replay.batches[batch_id] = results
        self.send_json(200, self.batch_view(batch_id))
        self.note(200, f"batch {batch_id} with {len(results)} requests")

    def batch_view(self, batch_id: str) -> dict:
        count = len(self.replay.batches[batch_id])
        host = self.headers.get("host", "127.0.0.1:8765")
        return {
            "id": batch_id,
            "type": "message_batch",
            "processing_status": "ended",
            "request_counts": {"processing": 0, "succeeded": count, "errored": 0, "canceled": 0, "expired": 0},
            "created_at": "2026-12-22T09:00:00Z",
            "ended_at": "2026-12-22T09:00:01Z",
            "expires_at": "2026-12-23T09:00:00Z",
            "archived_at": None,
            "cancel_initiated_at": None,
            "results_url": f"http://{host}/v1/messages/batches/{batch_id}/results",
        }

    def batch_get(self, batch_id: str, results: bool) -> None:
        if not results:
            self.send_json(200, self.batch_view(batch_id))
            self.note(200, f"batch {batch_id}")
            return
        lines = "".join(json.dumps(item) + "\n" for item in self.replay.batches[batch_id])
        data = lines.encode()
        self.send_response(200)
        self.send_header("content-type", "application/binary")
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)
        self.note(200, f"batch {batch_id} results")

    # --- OpenAI Responses (plain replies)

    def openai_responses(self) -> None:
        problem = self.key_problem(self.sent_key())
        body = self.read_body()
        if body is None:
            return
        if problem:
            self.send_json(401, {"error": {"message": problem, "type": "invalid_request_error", "param": None, "code": "invalid_api_key"}})
            self.note(401, "invalid_api_key")
            return
        given = body.get("input", "")
        if isinstance(given, str):
            messages = [{"role": "user", "content": given}]
        else:
            messages = [
                {
                    "role": item.get("role", "user"),
                    "content": item["content"]
                    if isinstance(item.get("content"), str)
                    else [
                        {"type": "text", "text": part.get("text", "")}
                        for part in item.get("content", [])
                        if part.get("type") in ("input_text", "output_text")
                    ],
                }
                for item in given
                if item.get("role") in ("user", "assistant")
            ]
        request = {
            "model": body.get("model", "replay"),
            "max_tokens": body.get("max_output_tokens") or 4096,
            "system": body.get("instructions") or "",
            "messages": messages,
            "output_config": {"effort": (body.get("reasoning") or {}).get("effort") or DEFAULT_EFFORT},
        }
        message, reply = self.replay.message(request)
        text = "".join(block["text"] for block in message["content"] if block["type"] == "text")
        usage = message["usage"]
        cut = message["stop_reason"] == "max_tokens"
        response = {
            "id": "resp_" + reply["id"],
            "object": "response",
            "created_at": 1797926400,
            "status": "incomplete" if cut else "completed",
            "incomplete_details": {"reason": "max_output_tokens"} if cut else None,
            "error": None,
            "model": request["model"],
            "instructions": body.get("instructions"),
            "max_output_tokens": body.get("max_output_tokens"),
            "output": [
                {
                    "type": "message",
                    "id": "msg_" + reply["id"],
                    "status": "incomplete" if cut else "completed",
                    "role": "assistant",
                    "content": [{"type": "output_text", "text": text, "annotations": []}],
                }
            ],
            "parallel_tool_calls": True,
            "tool_choice": "auto",
            "tools": [],
            "usage": {
                "input_tokens": usage["input_tokens"],
                "input_tokens_details": {"cached_tokens": 0},
                "output_tokens": usage["output_tokens"],
                "output_tokens_details": {"reasoning_tokens": usage["output_tokens_details"]["thinking_tokens"]},
                "total_tokens": usage["input_tokens"] + usage["output_tokens"],
            },
        }
        self.send_json(200, response, {"x-request-id": "req_" + reply["id"]})
        self.note(200, f"responses: {response['status']}  ({reply['id']})")


    # --- Google Interactions (plain replies)

    def google_interactions(self) -> None:
        problem = self.key_problem(self.sent_key())
        body = self.read_body()
        if body is None:
            return
        if problem:
            self.send_json(400 if problem != "No API key was sent." else 403, {"error": {"code": "invalid_request", "message": problem}})
            self.note(400, "invalid_request: " + problem)
            return
        given = body.get("input", "")
        if isinstance(given, str):
            question = given
        else:
            question = " ".join(
                part.get("text", "")
                for item in given
                for part in (item.get("content", []) if isinstance(item, dict) and "content" in item else [item])
                if isinstance(part, dict) and part.get("type") == "text"
            )
        config = body.get("generation_config") or {}
        request = {
            "model": body.get("model", "replay"),
            "max_tokens": config.get("max_output_tokens") or 4096,
            "system": body.get("system_instruction") or "",
            "messages": [{"role": "user", "content": question}],
            "output_config": {"effort": config.get("thinking_level") or DEFAULT_EFFORT},
        }
        message, reply = self.replay.message(request)
        text = "".join(block["text"] for block in message["content"] if block["type"] == "text")
        usage = message["usage"]
        thought = usage["output_tokens_details"]["thinking_tokens"]
        cut = message["stop_reason"] == "max_tokens"
        response = {
            "id": "v1_" + reply["id"],
            "object": "interaction",
            "status": "incomplete" if cut else "completed",
            "model": request["model"],
            "steps": [{"type": "model_output", "content": [{"type": "text", "text": text}]}],
            "usage": {
                "total_input_tokens": usage["input_tokens"],
                "total_output_tokens": usage["output_tokens"] - thought,
                "total_thought_tokens": thought,
                "total_cached_tokens": 0,
                "total_tokens": usage["input_tokens"] + usage["output_tokens"],
            },
        }
        self.send_json(200, response)
        self.note(200, f"interactions: {response['status']}  ({reply['id']})")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Answer model SDKs with recorded replies.")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args(argv)
    replay = Replay()
    Handler.replay = replay
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(
        f"Replay server listening on http://127.0.0.1:{args.port} "
        f"with {len(replay.recordings)} recordings. Press Ctrl+C to stop.",
        flush=True,
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main(sys.argv[1:])
