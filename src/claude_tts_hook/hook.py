from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from .backends import get_backend
from .config import Config, load_config


def _parse_content(raw: Any) -> str:
    if isinstance(raw, str):
        return raw
    if isinstance(raw, list):
        parts = [
            b["text"]
            for b in raw
            if isinstance(b, dict) and b.get("type") == "text"
        ]
        return "\n".join(parts)
    return str(raw) if raw else ""


def _extract_role_and_text(data: dict[str, Any]) -> tuple[str, str]:
    # パターン1: フラット構造 {"role": "assistant", "content": [...], ...}
    role = data.get("role", "")
    raw = data.get("content") or data.get("message") or data.get("text") or ""

    # パターン2: ネスト構造 {"message": {"role": "assistant", "content": [...]}, ...}
    if not role and isinstance(data.get("message"), dict):
        nested: dict[str, Any] = data["message"]
        role = nested.get("role", "")
        raw = nested.get("content") or nested.get("text") or raw

    return role, _parse_content(raw)


def _write_debug_log(data: dict[str, Any]) -> None:
    log_dir = Path.home() / ".cache" / "claude-tts-hook"
    log_dir.mkdir(parents=True, exist_ok=True)
    entry = f"[{datetime.now().isoformat()}] {json.dumps(data, ensure_ascii=False)[:800]}\n"
    with (log_dir / "debug.log").open("a", encoding="utf-8") as f:
        f.write(entry)


def _run_hook() -> None:
    try:
        data = json.load(sys.stdin)
    except json.JSONDecodeError:
        return

    cfg = load_config()

    if cfg.debug:
        _write_debug_log(data)

    role, text = _extract_role_and_text(data)
    if role and role != "assistant":
        return
    if not text.strip():
        return

    backend = get_backend(cfg)
    try:
        backend.speak(text)
    except Exception as e:
        print(f"claude-tts-hook error: {e}", file=sys.stderr)
