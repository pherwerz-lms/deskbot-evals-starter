"""Every setting that changes when models change, in one place.

The lessons say "the small model". This file says which model that is, for
each vendor, and what it costs. When a vendor renames or retires a model,
change it here and nowhere else. Checked on each vendor's pricing page on
22 December 2026.
"""

import os

# Which vendor deskbot.llm uses for live calls: "anthropic", "openai" or "google".
VENDOR = os.environ.get("DESKBOT_VENDOR", "anthropic")

# The small, cheap model of each vendor.
SMALL_MODELS = {
    "anthropic": "claude-haiku-5-5",
    "openai": "gpt-6-luna",
    "google": "gemini-3.5-flash-lite",
}
SMALL_MODEL = SMALL_MODELS[VENDOR]

# A larger model, to try as a judge in module 6.
LARGE_MODELS = {
    "anthropic": "claude-sonnet-5-6",
    "openai": "gpt-6.2-sol",
    "google": "gemini-helium",
}
LARGE_MODEL = LARGE_MODELS[VENDOR]

# US dollars per million tokens, for short prompts (up to 100,000 tokens at
# Anthropic, 272,000 at OpenAI). "cache_write" is the price of writing to the
# shortest cache (5 minutes at Anthropic, 30 minutes at OpenAI). None means
# that the price is not recorded here, not that there is none.
PRICES = {
    "claude-haiku-5-5": {"input": 0.10, "output": 0.50, "cache_write": 0.125, "cache_read": 0.01},
    "claude-sonnet-5-6": {"input": 2.00, "output": 10.00, "cache_write": 2.50, "cache_read": 0.10},
    "gpt-6-luna": {"input": 0.10, "output": 0.50, "cache_write": 0.125, "cache_read": 0.01},
    "gpt-6.2-sol": {"input": 2.00, "output": 10.00, "cache_write": None, "cache_read": None},
    "gemini-3.5-flash-lite": {"input": 0.30, "output": 2.50, "cache_write": None, "cache_read": None},
    "gemini-helium": {"input": 1.50, "output": 7.50, "cache_write": None, "cache_read": None},
}

# The replay server on your own computer. It accepts only this key.
REPLAY_URL = "http://127.0.0.1:8765"
REPLAY_KEY = "replay-key"
