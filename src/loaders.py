"""Per-format document loaders.
"""
from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from pypdf import PdfReader


@dataclass
class Document:
    """A unit of content with provenance metadata.

    `metadata` keys we use:
        source: filename
        format: "pdf" | "md" | "txt"
        page:    int   (PDF only)
        section: str   (MD only — heading text)
        chunk_index: int  (added later by the chunker)
    """
    content: str
    metadata: dict[str, Any] = field(default_factory=dict)


# --- per-format loaders --------------------------------------------------

def load_pdf(path: Path) -> list[Document]:
    """One Document per non-empty page."""
    reader = PdfReader(str(path))
    out: list[Document] = []
    for i, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or "").strip()
        if not text:
            continue
        out.append(
            Document(
                content=text,
                metadata={"source": path.name, "format": "pdf", "page": i},
            )
        )
    return out


_HEADER_RE = re.compile(r"^(#{2,3})\s+(.+?)\s*$", re.MULTILINE)


def load_markdown(path: Path) -> list[Document]:
    """One Document per `##`/`###` section.

    Anything before the first `##` becomes an `(intro)` section so the
    H1 title and lead paragraph are still indexed.
    """
    text = path.read_text(encoding="utf-8")
    matches = list(_HEADER_RE.finditer(text))

    if not matches:
        body = text.strip()
        if not body:
            return []
        return [
            Document(
                content=body,
                metadata={"source": path.name, "format": "md", "section": "(intro)"},
            )
        ]

    out: list[Document] = []

    # text before the first ## header (typically the H1 + lead paragraph)
    if matches[0].start() > 0:
        intro = text[: matches[0].start()].strip()
        if intro:
            out.append(
                Document(
                    content=intro,
                    metadata={"source": path.name, "format": "md", "section": "(intro)"},
                )
            )

    for i, m in enumerate(matches):
        title = m.group(2).strip()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        body = text[m.start() : end].strip()
        if body:
            out.append(
                Document(
                    content=body,
                    metadata={"source": path.name, "format": "md", "section": title},
                )
            )

    return out


def load_text(path: Path) -> list[Document]:
    """One Document for the whole file. The chunker handles paragraph splits."""
    body = path.read_text(encoding="utf-8").strip()
    if not body:
        return []
    return [
        Document(
            content=body,
            metadata={"source": path.name, "format": "txt"},
        )
    ]


# --- dispatch ------------------------------------------------------------

LOADERS: dict[str, Callable[[Path], list[Document]]] = {
    ".pdf": load_pdf,
    ".md": load_markdown,
    ".txt": load_text,
}


def load_path(path: Path) -> list[Document]:
    loader = LOADERS.get(path.suffix.lower())
    if loader is None:
        raise ValueError(f"No loader registered for {path.suffix!r}")
    return loader(path)


def load_directory(root: Path) -> list[Document]:
    """Load every supported file under `root`. Stable order by filename."""
    out: list[Document] = []
    for ext in LOADERS:
        for path in sorted(root.glob(f"*{ext}")):
            out.extend(load_path(path))
    return out


# --- smoke check ---------------------------------------------------------

def _summarise(docs: list[Document]) -> None:
    by_source: dict[str, int] = {}
    for d in docs:
        by_source[d.metadata.get("source", "?")] = (
            by_source.get(d.metadata.get("source", "?"), 0) + 1
        )
    for src, n in sorted(by_source.items()):
        print(f"  {src}: {n} document(s)")


if __name__ == "__main__":
    from src.config import settings

    docs = load_directory(settings.docs_path)
    print(f"Loaded {len(docs)} document(s) from {settings.docs_path}", file=sys.stderr)
    _summarise(docs)
