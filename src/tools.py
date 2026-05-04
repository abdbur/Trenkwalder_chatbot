"""Tool dispatch + result formatting.

This module owns the behaviour:

  - run a named tool with parsed arguments
  - wrap results in <document>/<tool_result> tags so the model treats
    them as data, not instructions
  - attach the trusted employee id to HR calls
  - surface any handler exception as a structured tool_result block
    rather than crashing the loop
"""
from __future__ import annotations

import json
import logging
from typing import Any

from src.config import settings
from src.retrieval import search
from src.services import EmployeeNotFound, FieldNotAvailable, get_employee_info


logger = logging.getLogger("trenkwalder.tools")


# --- handlers ------------------------------------------------------------

def _handle_search_documents(args: dict[str, Any], trace_id: str) -> str:
    query = args.get("query", "")
    k = args.get("k") or settings.retrieval_k
    hits = search(query, k=k)
    logger.info(
        "[trace=%s] tool_result name=search_documents n_results=%d",
        trace_id,
        len(hits),
    )
    if not hits:
        return _empty_search_result()
    return _format_search_hits(hits)


def _handle_get_employee_info(args: dict[str, Any], trace_id: str) -> str:
    trusted_id = settings.default_employee_id
    field = args.get("field")
    try:
        result = get_employee_info(trusted_id, field=field)
    except (EmployeeNotFound, FieldNotAvailable) as e:
        logger.info(
            "[trace=%s] tool_result name=get_employee_info ok=false type=%s",
            trace_id,
            type(e).__name__,
        )
        return _format_tool_error(
            "get_employee_info", str(e), type(e).__name__
        )

    logger.info(
        "[trace=%s] tool_result name=get_employee_info ok=true fields=%s",
        trace_id,
        sorted(result.keys()),
    )
    return _format_tool_result("get_employee_info", result)


HANDLERS = {
    "search_documents": _handle_search_documents,
    "get_employee_info": _handle_get_employee_info,
}


# --- public dispatch -----------------------------------------------------

def dispatch(name: str, args_json: str, trace_id: str) -> str:
    try:
        args = json.loads(args_json) if args_json else {}
    except json.JSONDecodeError as e:
        logger.warning(
            "[trace=%s] tool_call malformed_args name=%s err=%s",
            trace_id,
            name,
            e,
        )
        return _format_tool_error(
            name, "invalid arguments", "JSONDecodeError", details=str(e)
        )

    logger.info(
        "[trace=%s] tool_call name=%s args_keys=%s",
        trace_id,
        name,
        sorted(args.keys()),
    )

    handler = HANDLERS.get(name)
    if handler is None:
        return _format_tool_error(name, f"unknown tool: {name}", "UnknownTool")

    try:
        return handler(args, trace_id)
    except Exception as e:
        logger.exception("[trace=%s] tool_handler_error name=%s", trace_id, name)
        return _format_tool_error(name, str(e), type(e).__name__)


# --- formatters (helpers) ------------------------------------------------

def _format_search_hits(hits: list[dict[str, Any]]) -> str:
    parts: list[str] = []
    for hit in hits:
        md = hit["metadata"] or {}
        attrs = [f'source="{md.get("source", "?")}"']
        if "page" in md:
            attrs.append(f'page="{md["page"]}"')
        if "section" in md and md["section"] != "(intro)":
            section = str(md["section"]).replace('"', "'")
            attrs.append(f'section="{section}"')
        parts.append(
            f"<document {' '.join(attrs)}>\n{hit['content']}\n</document>"
        )
    return "\n\n".join(parts)


def _empty_search_result() -> str:
    return (
        '<tool_result name="search_documents" status="empty">\n'
        '{"results": [], "note": "no relevant content found"}\n'
        "</tool_result>"
    )


def _format_tool_result(name: str, payload: Any) -> str:
    return (
        f'<tool_result name="{name}">\n'
        f"{json.dumps(payload)}\n"
        f"</tool_result>"
    )


def _format_tool_error(
    name: str, message: str, type_: str, *, details: str | None = None
) -> str:
    payload: dict[str, Any] = {"error": message, "type": type_}
    if details is not None:
        payload["details"] = details
    return (
        f'<tool_result name="{name}" status="error">\n'
        f"{json.dumps(payload)}\n"
        f"</tool_result>"
    )
