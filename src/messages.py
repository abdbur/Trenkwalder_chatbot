"""User-facing copy — banners, errors, and assistant fall-back replies.
"""
from __future__ import annotations


# --- CLI banner & control --------------------------------------------------

BANNER_TITLE = "Trenkwalder Chatbot"
BANNER_HINT = "ask anything · /whoami · /vacation · :reset · :q"
ACTING_AS = "acting as employee {employee_id}"

THINKING = "thinking..."
SESSION_CLEARED = "session cleared."


# --- built-in command output ----------------------------------------------

WHOAMI = "{name} ({employee_id}) — {department}, manager: {manager}"
VACATION_LEFT = "You have {n} vacation days left."

ERROR_PREFIX = "[error] "  # prepended to surfaced exceptions in builtins


# --- assistant fall-back replies ------------------------------------------

LLM_UNREACHABLE = "Sorry — I couldn't reach the model. Please try again."

TOOL_LOOP_CAP_REACHED = (
    "I had to stop after several tool-calling rounds without "
    "reaching a final answer. Could you rephrase the question?"
)


# --- config ---------------------------------------------------------------

MISSING_API_KEY = (
    "OPENAI_API_KEY is not set. Copy .env.example to .env and fill it in."
)
