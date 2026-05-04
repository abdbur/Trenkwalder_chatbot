"""LLM tool-calling loop.

Runs one user turn against the model, executes any tool calls it
requests, loops until a final answer, trims session history, and
surfaces any LLM API failure as a single clean fall-back string.
"""
from __future__ import annotations

import logging
import time
import uuid
from typing import Any

from openai import OpenAI, OpenAIError

from src.config import settings
from src.messages import LLM_UNREACHABLE, TOOL_LOOP_CAP_REACHED
from src.prompts import SYSTEM_PROMPT
from src.tool_schemas import TOOLS
from src.tools import dispatch


logger = logging.getLogger("trenkwalder.router")


MAX_TOOL_ROUNDS = 5


# --- public API -----------------------------------------------------------

def new_session() -> list[dict[str, Any]]:
    """Fresh conversation: system message only."""
    return [{"role": "system", "content": SYSTEM_PROMPT}]


def chat(session: list[dict[str, Any]], user_text: str) -> str:
    settings.require_api_key()
    trace_id = uuid.uuid4().hex[:6]
    started = time.monotonic()

    session.append({"role": "user", "content": user_text})

    client = OpenAI(api_key=settings.openai_api_key)
    n_tool_calls = 0

    try:
        for round_idx in range(MAX_TOOL_ROUNDS):
            logger.info(
                "[trace=%s] llm_call round=%d model=%s n_messages=%d",
                trace_id,
                round_idx,
                settings.openai_chat_model,
                len(session),
            )
            resp = client.chat.completions.create(
                model=settings.openai_chat_model,
                messages=session,
                tools=TOOLS,
                tool_choice="auto",
                temperature=0.0,
            )
            msg = resp.choices[0].message
            session.append(msg.model_dump(exclude_none=True))

            if not msg.tool_calls:
                final = msg.content or ""
                _log_response(trace_id, n_tool_calls, started)
                _trim_in_place(session)
                return final

            for call in msg.tool_calls:
                n_tool_calls += 1
                result = dispatch(
                    call.function.name,
                    call.function.arguments,
                    trace_id,
                )
                session.append(
                    {
                        "role": "tool",
                        "tool_call_id": call.id,
                        "content": result,
                    }
                )

        logger.warning("[trace=%s] tool_round_cap_reached", trace_id)
        _trim_in_place(session)
        return TOOL_LOOP_CAP_REACHED

    except OpenAIError as e:
        logger.error("[trace=%s] llm_error type=%s", trace_id, type(e).__name__)
        return LLM_UNREACHABLE


# --- helpers --------------------------------------------------------------

def _trim(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Cap history at system + last MAX_HISTORY_MESSAGES non-system messages."""
    cap = settings.max_history_messages
    head = [m for m in messages if m.get("role") == "system"][:1]
    tail = [m for m in messages if m.get("role") != "system"]
    if len(tail) > cap:
        tail = tail[-cap:]
    return head + tail


def _trim_in_place(session: list[dict[str, Any]]) -> None:
    trimmed = _trim(session)
    if len(trimmed) != len(session):
        session[:] = trimmed


def _log_response(trace_id: str, n_tool_calls: int, started: float) -> None:
    elapsed_ms = int((time.monotonic() - started) * 1000)
    logger.info(
        "[trace=%s] assistant_response n_tool_calls=%d latency_ms=%d",
        trace_id,
        n_tool_calls,
        elapsed_ms,
    )
