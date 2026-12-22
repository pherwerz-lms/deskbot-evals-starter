"""Picks the vendor file named by DESKBOT_VENDOR (see settings.py).

The rest of Deskbot imports ask and make_client from here, and never
imports a vendor's SDK itself.
"""

from settings import VENDOR

if VENDOR == "openai":
    from deskbot.llm_openai import Reply, ask, make_client
elif VENDOR == "google":
    from deskbot.llm_google import Reply, ask, make_client
else:
    from deskbot.llm_anthropic import Reply, ask, make_client

__all__ = ["Reply", "ask", "make_client"]
