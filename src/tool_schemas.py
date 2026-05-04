"""OpenAI tool schemas — the contract the model sees.

Pure data. Iterate here to add/rename tools or tweak descriptions; the
dispatcher in `tools.py` will need a matching handler entry.
"""
from __future__ import annotations

from typing import Any


TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "search_documents",
            "description": (
                "Semantic search over the company's internal handbook and "
                "policy documents (PDF, Markdown, TXT). Use this when the "
                "user asks about company policies, benefits, procedures, "
                "code of conduct, or any content that lives in the corporate "
                "handbook. Do NOT use this for the current user's personal "
                "data such as their own vacation balance, manager, or "
                "department — for that, use get_employee_info instead."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": (
                            "Natural-language search query, ideally rewritten "
                            "to be self-contained (no pronouns referring to "
                            "prior turns)."
                        ),
                    },
                    "k": {
                        "type": "integer",
                        "description": "Number of chunks to retrieve. Default 4.",
                    },
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_employee_info",
            "description": (
                "Fetch personal employment data for the current user from "
                "the HR system: vacation balance, sick days, manager, "
                "department, start date, etc. Use this when the user asks "
                "about THEIR OWN personal data (treat 'my', 'I', 'me' as "
                "the current user). Do NOT use this for company-wide policy "
                "questions — for that, use search_documents instead."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "field": {
                        "type": "string",
                        "description": (
                            "Optional specific field to fetch. Omit to fetch "
                            "the full record."
                        ),
                        "enum": [
                            "vacation_days_total",
                            "vacation_days_used",
                            "vacation_days_left",
                            "sick_days_used",
                            "remote_days_per_week",
                            "manager",
                            "department",
                            "start_date",
                            "name",
                            "email",
                        ],
                    },
                },
            },
        },
    },
]
