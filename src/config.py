from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

_REPO_ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Settings:
    openai_api_key: str
    openai_chat_model: str
    openai_embed_model: str
    default_employee_id: str
    chroma_path: Path
    docs_path: Path
    max_history_messages: int
    retrieval_k: int
    log_level: str

    def require_api_key(self) -> None:
        if not self.openai_api_key:
            raise RuntimeError(
                "OPENAI_API_KEY is not set. Copy .env.example to .env and fill it in."
            )


def _load() -> Settings:
    return Settings(
        openai_api_key=os.getenv("OPENAI_API_KEY", ""),
        openai_chat_model=os.getenv("OPENAI_CHAT_MODEL", "gpt-4o"),
        openai_embed_model=os.getenv("OPENAI_EMBED_MODEL", "text-embedding-3-small"),
        default_employee_id=os.getenv("DEFAULT_EMPLOYEE_ID", "E001"),
        chroma_path=Path(os.getenv("CHROMA_PATH", _REPO_ROOT / ".chroma")),
        docs_path=Path(os.getenv("DOCS_PATH", _REPO_ROOT / "data" / "docs")),
        max_history_messages=int(os.getenv("MAX_HISTORY_MESSAGES", "12")),
        retrieval_k=int(os.getenv("RETRIEVAL_K", "4")),
        log_level=os.getenv("LOG_LEVEL", "INFO"),
    )


settings = _load()
