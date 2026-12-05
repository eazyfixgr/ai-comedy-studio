"""Structured-ish logging to console and rotating files."""

from __future__ import annotations

import logging
import logging.handlers
from pathlib import Path

from app.core.redaction import redact

_configured = False


class RedactingFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        return redact(super().format(record))


def setup_logging(logs_dir: Path, level: int = logging.INFO) -> logging.Logger:
    global _configured
    logs_dir.mkdir(parents=True, exist_ok=True)
    root = logging.getLogger("ai_comedy_studio")

    if _configured:
        return root

    root.setLevel(level)
    formatter = RedactingFormatter(
        "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    file_handler = logging.handlers.RotatingFileHandler(
        logs_dir / "app.log",
        maxBytes=2_000_000,
        backupCount=3,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)
    root.addHandler(file_handler)

    console = logging.StreamHandler()
    console.setFormatter(formatter)
    root.addHandler(console)

    _configured = True
    return root


def get_logger(name: str = "") -> logging.Logger:
    suffix = f".{name}" if name else ""
    return logging.getLogger(f"ai_comedy_studio{suffix}")
