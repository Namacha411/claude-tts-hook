from __future__ import annotations

import json
import sys

from .backends import get_backend
from .config import load_config


def _extract_text(data: dict) -> str:
    # "message" field: string or list of content blocks
    msg = data.get("message") or data.get("content") or data.get("text") or ""
    if isinstance(msg, str):
        return msg
    if isinstance(msg, list):
        parts = []
        for block in msg:
            if isinstance(block, dict) and block.get("type") == "text":
                parts.append(block.get("text", ""))
            elif isinstance(block, str):
                parts.append(block)
        return " ".join(parts)
    return str(msg)


def _run_hook() -> None:
    try:
        data = json.load(sys.stdin)
    except json.JSONDecodeError:
        return

    role = data.get("role", "")
    if role and role != "assistant":
        return

    text = _extract_text(data)
    if not text.strip():
        return

    cfg = load_config()
    backend = get_backend(cfg)
    try:
        backend.speak(text)
    except Exception as e:
        print(f"claude-tts-hook error: {e}", file=sys.stderr)
