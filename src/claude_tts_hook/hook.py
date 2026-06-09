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
    with (log_dir / "debug.log").open("a", encoding="utf-8", errors="replace") as f:
        f.write(entry)


def _handle_delta(data: dict[str, Any], cfg: Config) -> None:
    delta: str = data.get("delta", "")
    message_id: str = data.get("message_id", "")
    final: bool = data.get("final", False)

    if not message_id:
        return

    cache_dir = Path.home() / ".cache" / "claude-tts-hook"
    cache_dir.mkdir(parents=True, exist_ok=True)
    tmp = cache_dir / f"{message_id}.tmp"

    if delta:
        with tmp.open("a", encoding="utf-8") as f:
            f.write(delta)

    if final and tmp.exists():
        full_text = tmp.read_text(encoding="utf-8")
        tmp.unlink()
        if full_text.strip():
            try:
                backend = get_backend(cfg)
            except Exception as e:
                _write_debug_log({"event": "backend_error", "error": str(e)})
                print(f"claude-tts-hook error: {e}", file=sys.stderr)
                return
            try:
                _write_debug_log({"event": "speak_start", "backend": cfg.backend, "text_len": len(full_text)})
                backend.speak(full_text)
                _write_debug_log({"event": "speak_done"})
            except Exception as e:
                _write_debug_log({"event": "speak_error", "error": str(e), "type": type(e).__name__})
                print(f"claude-tts-hook error: {e}", file=sys.stderr)


def _handle_permission_request(data: dict[str, Any], cfg: Config) -> None:
    tool_name: str = data.get("tool_name", "")
    tool_input: dict = data.get("tool_input", {})

    if tool_name == "Bash":
        text = f"Bash: {tool_input.get('command', '')}"
    elif tool_name in ("Edit", "Write", "MultiEdit"):
        text = f"ファイル編集: {tool_input.get('file_path', '')}"
    elif tool_name == "Read":
        text = f"ファイル読み込み: {tool_input.get('file_path', '')}"
    else:
        text = tool_name

    if not text.strip():
        return

    backend = get_backend(cfg)
    try:
        if cfg.debug:
            _write_debug_log({"event": "permission_request", "tool_name": tool_name, "text": text})
        backend.speak(text)
    except Exception as e:
        if cfg.debug:
            _write_debug_log({"event": "speak_error", "error": str(e), "type": type(e).__name__})
        print(f"claude-tts-hook error: {e}", file=sys.stderr)


def _run_hook() -> None:
    try:
        raw = sys.stdin.buffer.read()
        data = json.loads(raw.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return

    cfg = load_config()

    if not cfg.enabled:
        return

    if cfg.debug:
        _write_debug_log(data)

    if data.get("hook_event_name") == "PermissionRequest":
        _handle_permission_request(data, cfg)
        return

    if "delta" in data:
        _handle_delta(data, cfg)
        return

    # Legacy role/content format
    role, text = _extract_role_and_text(data)
    if role and role != "assistant":
        return
    if not text.strip():
        return

    try:
        backend = get_backend(cfg)
    except Exception as e:
        _write_debug_log({"event": "backend_error", "error": str(e)})
        print(f"claude-tts-hook error: {e}", file=sys.stderr)
        return
    try:
        backend.speak(text)
    except Exception as e:
        print(f"claude-tts-hook error: {e}", file=sys.stderr)
