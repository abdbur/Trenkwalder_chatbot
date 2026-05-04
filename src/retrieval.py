"""Chunker + persistent Chroma index + search().
"""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path
from typing import Any

import chromadb
from openai import OpenAI

from src.config import settings
from src.loaders import Document, load_path

CHUNK_CHARS = 2000
OVERLAP_CHARS = 200

COLLECTION = "docs"


# --- chunking ------------------------------------------------------------

def chunk_documents(
    docs: list[Document],
    chunk_chars: int = CHUNK_CHARS,
    overlap_chars: int = OVERLAP_CHARS,
) -> list[Document]:
    out: list[Document] = []
    for doc in docs:
        for idx, content in enumerate(_split(doc.content, chunk_chars, overlap_chars)):
            out.append(
                Document(
                    content=content,
                    metadata={**doc.metadata, "chunk_index": idx},
                )
            )
    return out


def _split(text: str, chunk_chars: int, overlap_chars: int) -> list[str]:
    text = text.strip()
    if len(text) <= chunk_chars:
        return [text] if text else []

    chunks: list[str] = []
    current = ""
    for para in text.split("\n\n"):
        if not current:
            current = para
            continue
        if len(current) + 2 + len(para) <= chunk_chars:
            current = f"{current}\n\n{para}"
        else:
            chunks.append(current.strip())
            tail = current[-overlap_chars:] if overlap_chars > 0 else ""
            current = f"{tail}\n\n{para}".strip()
    if current:
        chunks.append(current.strip())

    # any single paragraph still over budget → hard char split
    final: list[str] = []
    for c in chunks:
        if len(c) <= chunk_chars:
            final.append(c)
            continue
        i = 0
        step = max(chunk_chars - overlap_chars, 1)
        while i < len(c):
            final.append(c[i : i + chunk_chars])
            i += step
    return final


# --- chroma --------------------------------------------------------------

def _collection() -> chromadb.Collection:
    client = chromadb.PersistentClient(path=str(settings.chroma_path))
    return client.get_or_create_collection(name=COLLECTION)


def _embed(texts: list[str]) -> list[list[float]]:
    settings.require_api_key()
    oai = OpenAI(api_key=settings.openai_api_key)
    resp = oai.embeddings.create(model=settings.openai_embed_model, input=texts)
    return [d.embedding for d in resp.data]


def _file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


# --- public API ----------------------------------------------------------

def build_index() -> dict[str, int]:
    """Refresh the index from data/docs/. Skips unchanged files."""
    docs_path = settings.docs_path
    if not docs_path.exists():
        raise FileNotFoundError(f"docs path not found: {docs_path}")

    coll = _collection()
    existing = coll.get(include=["metadatas"])
    by_source_hash: dict[str, str] = {}
    ids_by_source: dict[str, list[str]] = {}
    for cid, md in zip(existing.get("ids") or [], existing.get("metadatas") or []):
        if not md:
            continue
        src = md.get("source")
        if not src:
            continue
        if "source_hash" in md:
            by_source_hash[src] = md["source_hash"]
        ids_by_source.setdefault(src, []).append(cid)

    summary = {
        "files": 0,
        "skipped": 0,
        "indexed": 0,
        "chunks_added": 0,
        "chunks_removed": 0,
    }

    seen: set[str] = set()
    for ext in (".pdf", ".md", ".txt"):
        for path in sorted(docs_path.glob(f"*{ext}")):
            summary["files"] += 1
            seen.add(path.name)
            current_hash = _file_hash(path)

            if by_source_hash.get(path.name) == current_hash:
                summary["skipped"] += 1
                continue

            old_ids = ids_by_source.get(path.name, [])
            if old_ids:
                coll.delete(ids=old_ids)
                summary["chunks_removed"] += len(old_ids)

            chunked = chunk_documents(load_path(path))
            if not chunked:
                continue

            for d in chunked:
                d.metadata["source_hash"] = current_hash

            texts = [d.content for d in chunked]
            embeddings = _embed(texts)
            ids = [f"{path.name}:{i}:{current_hash[:8]}" for i in range(len(chunked))]
            coll.add(
                ids=ids,
                documents=texts,
                embeddings=embeddings,
                metadatas=[d.metadata for d in chunked],
            )
            summary["indexed"] += 1
            summary["chunks_added"] += len(chunked)

    # remove chunks for files that no longer exist on disk
    for source, cids in ids_by_source.items():
        if source not in seen:
            coll.delete(ids=cids)
            summary["chunks_removed"] += len(cids)

    return summary


def search(query: str, k: int | None = None) -> list[dict[str, Any]]:
    """Top-k chunks for `query`. Each hit: content, metadata, distance."""
    coll = _collection()
    if coll.count() == 0:
        return []
    k = k or settings.retrieval_k
    embedding = _embed([query])[0]
    res = coll.query(query_embeddings=[embedding], n_results=k)
    out: list[dict[str, Any]] = []
    for i in range(len(res["ids"][0])):
        out.append(
            {
                "content": res["documents"][0][i],
                "metadata": res["metadatas"][0][i],
                "distance": res["distances"][0][i],
            }
        )
    return out


# --- CLI -----------------------------------------------------------------

def _format_citation(md: dict[str, Any]) -> str:
    parts = [str(md.get("source", "?"))]
    if "page" in md:
        parts.append(f"p.{md['page']}")
    if "section" in md and md["section"] != "(intro)":
        parts.append(str(md["section"]))
    return " — ".join(parts)


def _cmd_build() -> int:
    print("Building index...", file=sys.stderr)
    summary = build_index()
    for k, v in summary.items():
        print(f"  {k}: {v}", file=sys.stderr)
    return 0


def _cmd_search(query: str) -> int:
    hits = search(query)
    if not hits:
        print(
            "No results. Have you built the index?  →  make index",
            file=sys.stderr,
        )
        return 1
    for i, hit in enumerate(hits, start=1):
        print(f"\n[{i}] {_format_citation(hit['metadata'])}  (distance={hit['distance']:.3f})")
        snippet = hit["content"].strip().replace("\n", " ")
        print(snippet[:300] + ("..." if len(snippet) > 300 else ""))
    return 0


def main() -> int:
    args = sys.argv[1:]
    if not args:
        print(
            "usage:\n"
            "  python -m src.retrieval build\n"
            "  python -m src.retrieval search QUERY...",
            file=sys.stderr,
        )
        return 1
    cmd, *rest = args
    if cmd == "build":
        return _cmd_build()
    if cmd == "search":
        if not rest:
            print("missing query", file=sys.stderr)
            return 1
        return _cmd_search(" ".join(rest))
    print(f"unknown command: {cmd}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
