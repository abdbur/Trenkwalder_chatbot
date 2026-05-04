"""CLI presentation layer.

Thin REPL — formatting and I/O only, no business logic. The LLM-driven
loop replaces the body of `handle()` in M4.
"""
from __future__ import annotations

import sys

from rich.console import Console
from rich.panel import Panel

from src.config import settings
from src.services import EmployeeNotFound, get_employee_info

console = Console()


def handle(text: str) -> str:
    text = text.strip()
    if not text:
        return ""

    if text.startswith("/whoami"):
        try:
            record = get_employee_info(settings.default_employee_id)
        except EmployeeNotFound as e:
            return f"[error] {e}"
        return (
            f"{record['name']} ({record['employee_id']}) — "
            f"{record['department']}, manager: {record['manager']}"
        )

    if text.startswith("/vacation"):
        try:
            record = get_employee_info(settings.default_employee_id, "vacation_days_left")
        except (EmployeeNotFound, Exception) as e:
            return f"[error] {e}"
        return f"You have {record['vacation_days_left']} vacation days left."

    return f"(echo) {text}"


def banner() -> None:
    console.print(
        Panel.fit(
            "[bold]Trenkwalder Chatbot — M1 skeleton[/bold]\n"
            f"acting as employee [cyan]{settings.default_employee_id}[/cyan]\n"
            "commands: /whoami  /vacation  :q",
            border_style="cyan",
        )
    )


def main() -> int:
    banner()
    while True:
        try:
            text = console.input("[bold green]you ›[/bold green] ")
        except (EOFError, KeyboardInterrupt):
            console.print()
            return 0
        if text.strip() in {":q", ":quit", "exit"}:
            return 0
        out = handle(text)
        if out:
            console.print(f"[bold magenta]bot ›[/bold magenta] {out}")


if __name__ == "__main__":
    sys.exit(main())
