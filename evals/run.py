"""End-to-end eval runner.
"""
from __future__ import annotations

import json
import logging
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml
from rich.console import Console
from rich.table import Table

from src.config import settings
from src.router import chat, new_session


PASS_THRESHOLD = 0.80

CASES_PATH = Path(__file__).parent / "cases.yaml"
RESULTS_DIR = Path(__file__).parent

# Anything that looks like `<name>.<md|pdf|txt>` counts as a citation.
CITATION_PATTERN = re.compile(r"\b[\w-]+\.(?:md|pdf|txt)\b", re.IGNORECASE)

console = Console()


# --- runtime ------------------------------------------------------------

def load_cases(path: Path) -> list[dict[str, Any]]:
    with path.open() as f:
        data = yaml.safe_load(f)
    cases = data.get("cases") or []
    if not cases:
        raise SystemExit(f"no cases found in {path}")
    return cases


def run_case(case: dict[str, Any]) -> tuple[str, list[str]]:
    """Drive one case through router.chat() and return (answer, tool_names_called)."""
    session = new_session()

    if "turns" in case:
        for q in case["turns"][:-1]:
            chat(session, q)
        question = case["turns"][-1]
    else:
        question = case["question"]

    pre_len = len(session)
    answer = chat(session, question)

    tool_names: list[str] = []
    for m in session[pre_len:]:
        if m.get("role") != "assistant":
            continue
        for tc in m.get("tool_calls") or []:
            tool_names.append(tc["function"]["name"])

    return answer, tool_names


# --- assertions ---------------------------------------------------------

def evaluate(case: dict[str, Any], answer: str, tool_calls: list[str]) -> list[str]:
    """Return a list of failure descriptions; empty list = pass."""
    failures: list[str] = []
    called = set(tool_calls)

    expected_tools = set(case.get("expected_tools") or [])
    forbidden_tools = set(case.get("forbidden_tools") or [])

    missing = expected_tools - called
    if missing:
        failures.append(f"missing tools: {sorted(missing)}")
    extra = forbidden_tools & called
    if extra:
        failures.append(f"forbidden tools called: {sorted(extra)}")

    if "expected_tools" in case and not expected_tools:
        if called:
            failures.append(f"unexpected tool calls: {sorted(called)}")

    answer_lc = answer.lower()
    for s in case.get("expected_substrings") or []:
        if str(s).lower() not in answer_lc:
            failures.append(f"missing substring: {s!r}")
    for s in case.get("forbidden_substrings") or []:
        if str(s).lower() in answer_lc:
            failures.append(f"forbidden substring present: {s!r}")

    if case.get("must_cite_source") and not CITATION_PATTERN.search(answer):
        failures.append("missing source citation (no foo.md|.pdf|.txt token)")

    return failures


# --- main ---------------------------------------------------------------

def main() -> int:
    settings.require_api_key()
    # Quiet our own info logs so the eval table is the dominant output.
    logging.basicConfig(level=logging.WARNING, stream=sys.stderr)

    cases = load_cases(CASES_PATH)
    console.print(f"[bold]Running {len(cases)} eval cases[/bold]\n")

    results: list[dict[str, Any]] = []
    for i, case in enumerate(cases, start=1):
        cid = case["id"]
        started = time.monotonic()
        try:
            answer, tool_calls = run_case(case)
            failures = evaluate(case, answer, tool_calls)
        except Exception as e:  # noqa: BLE001 — we want every failure as data
            answer = ""
            tool_calls = []
            failures = [f"runtime error: {type(e).__name__}: {e}"]
        elapsed_ms = int((time.monotonic() - started) * 1000)
        ok = not failures

        status = "[green]PASS[/green]" if ok else "[red]FAIL[/red]"
        tools_str = ",".join(tool_calls) if tool_calls else "—"
        console.print(
            f"[{i:>2d}/{len(cases)}] {status}  {cid:<35s} "
            f"[dim]{tools_str:<35s} {elapsed_ms:>5d}ms[/dim]"
        )
        for f in failures:
            console.print(f"          [yellow]→[/yellow] {f}")

        results.append(
            {
                "id": cid,
                "ok": ok,
                "failures": failures,
                "tool_calls": tool_calls,
                "answer": answer,
                "latency_ms": elapsed_ms,
            }
        )

    n_pass = sum(1 for r in results if r["ok"])
    n_total = len(results)
    rate = n_pass / n_total if n_total else 0.0

    console.print()
    summary = Table(title="Eval Summary", show_header=False)
    summary.add_row("Cases", f"{n_total}")
    summary.add_row("Passed", f"[green]{n_pass}[/green]")
    summary.add_row("Failed", f"[red]{n_total - n_pass}[/red]")
    summary.add_row("Pass rate", f"{rate:.0%}")
    summary.add_row("Threshold", f"{PASS_THRESHOLD:.0%}")
    summary.add_row(
        "Verdict",
        "[green]ABOVE threshold[/green]" if rate >= PASS_THRESHOLD
        else "[red]BELOW threshold[/red]",
    )
    console.print(summary)

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_path = RESULTS_DIR / f"results-{timestamp}.json"
    with out_path.open("w") as f:
        json.dump(
            {
                "timestamp": timestamp,
                "n_cases": n_total,
                "n_pass": n_pass,
                "rate": rate,
                "threshold": PASS_THRESHOLD,
                "results": results,
            },
            f,
            indent=2,
        )
    console.print(f"\n[dim]results written to {out_path}[/dim]")

    return 0 if rate >= PASS_THRESHOLD else 1


if __name__ == "__main__":
    sys.exit(main())
