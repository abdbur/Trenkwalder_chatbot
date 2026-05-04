"""CLI presentation layer.
"""
from __future__ import annotations

import logging
import sys

from rich.console import Console
from rich.panel import Panel

from src.config import settings
from src.messages import (
    ACTING_AS,
    BANNER_HINT,
    BANNER_TITLE,
    ERROR_PREFIX,
    SESSION_CLEARED,
    THINKING,
    VACATION_LEFT,
    WHOAMI,
)
from src.router import chat, new_session
from src.services import EmployeeNotFound, get_employee_info


console = Console()


QUIT_COMMANDS = {":q", ":quit", "exit"}
RESET_COMMANDS = {":reset", ":clear"}


# --- public entry --------------------------------------------------------

def main() -> int:
    _configure_logging()
    _print_banner()
    session = new_session()

    while True:
        try:
            text = console.input("[bold green]you ›[/bold green] ")
        except (EOFError, KeyboardInterrupt):
            console.print()
            return 0

        text = text.strip()
        if not text:
            continue
        if text in QUIT_COMMANDS:
            return 0
        if text in RESET_COMMANDS:
            session = new_session()
            console.print(f"[dim]{SESSION_CLEARED}[/dim]")
            continue

        builtin = _builtin(text)
        if builtin is not None:
            _print_bot(builtin)
            continue

        with console.status(f"[dim]{THINKING}[/dim]"):
            answer = chat(session, text)
        _print_bot(answer)


# --- helpers -------------------------------------------------------------

def _configure_logging() -> None:
    verbose = "--verbose" in sys.argv or "-v" in sys.argv
    level = (
        logging.DEBUG
        if verbose
        else getattr(logging, settings.log_level.upper(), logging.INFO)
    )
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s %(name)s — %(message)s",
        datefmt="%H:%M:%S",
        stream=sys.stderr,
    )


def _print_banner() -> None:
    console.print(
        Panel.fit(
            f"[bold]{BANNER_TITLE}[/bold]\n"
            f"{ACTING_AS.format(employee_id=settings.default_employee_id)}\n"
            f"{BANNER_HINT}",
            border_style="cyan",
        )
    )


def _print_bot(text: str) -> None:
    console.print(f"[bold magenta]bot ›[/bold magenta] {text}")


def _builtin(text: str) -> str | None:
    """Local shortcuts that bypass the LLM. Returns None if not a builtin."""
    if text.startswith("/whoami"):
        try:
            r = get_employee_info(settings.default_employee_id)
            return WHOAMI.format(
                name=r["name"],
                employee_id=r["employee_id"],
                department=r["department"],
                manager=r["manager"],
            )
        except EmployeeNotFound as e:
            return f"{ERROR_PREFIX}{e}"

    if text.startswith("/vacation"):
        try:
            r = get_employee_info(
                settings.default_employee_id, "vacation_days_left"
            )
            return VACATION_LEFT.format(n=r["vacation_days_left"])
        except Exception as e:  # noqa: BLE001
            return f"{ERROR_PREFIX}{e}"

    return None


if __name__ == "__main__":
    sys.exit(main())
