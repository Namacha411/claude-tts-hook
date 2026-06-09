from __future__ import annotations

import argparse
import dataclasses
import json
import sys
from pathlib import Path
from typing import Any

from .backends import get_backend
from .config import Config, VoisonaConfig, VoicevoxConfig, config_path, load_config, save_config

_BACKEND_CONFIGS: dict[str, type] = {
    "voisona": VoisonaConfig,
    "voicevox": VoicevoxConfig,
}


def _claude_settings_path() -> Path:
    return Path.home() / ".claude" / "settings.json"


def _mask_auth(auth: str | None) -> str | None:
    if not auth:
        return auth
    user, _, _ = auth.partition(":")
    return f"{user}:***"


def _parse_key(key: str) -> tuple[str | None, str]:
    """Return (backend_name_or_None, field_name)."""
    if "." in key:
        backend_name, field_name = key.split(".", 1)
        return backend_name, field_name
    if key in Config.__dataclass_fields__:
        return None, key
    raise KeyError(f"Unknown config key: {key!r}. Use 'backend.field' notation for backend-specific settings.")


def _parse_value(backend_name: str | None, field_name: str, raw: str, cfg: Config) -> Any:
    if raw.lower() in ("null", "none"):
        return None
    if backend_name is None:
        fields = Config.__dataclass_fields__
        current = getattr(cfg, field_name, None)
    else:
        backend_cls = _BACKEND_CONFIGS.get(backend_name)
        if backend_cls is None:
            raise KeyError(f"Unknown backend: {backend_name!r}")
        fields = backend_cls.__dataclass_fields__
        current = getattr(getattr(cfg, backend_name), field_name, None)

    field = fields.get(field_name)
    if field is None:
        raise KeyError(f"Unknown field: {field_name!r}")

    ftype = field.type
    if isinstance(ftype, str):
        ftype = eval(ftype, {"str": str, "int": int, "float": float, "bool": bool, "None": type(None)})

    if isinstance(getattr(field, "default", None), bool) or raw.lower() in ("true", "false"):
        return raw.lower() == "true"
    try:
        if isinstance(current, int) and not isinstance(current, bool):
            return int(raw)
        if isinstance(current, float):
            return float(raw)
    except (TypeError, ValueError):
        pass
    for t in (int, float):
        if ftype is t or (hasattr(ftype, "__args__") and t in ftype.__args__):
            try:
                return t(raw)
            except ValueError:
                pass
    return raw


def _cmd_init(args: argparse.Namespace) -> None:
    path = config_path()
    if path.exists() and not args.force:
        print(f"Config already exists at {path}. Use --force to overwrite.")
        sys.exit(1)
    save_config(Config())
    print(f"Config created: {path}")


def _cmd_show(args: argparse.Namespace) -> None:
    cfg = load_config()
    d = dataclasses.asdict(cfg)
    d["voisona"]["auth"] = _mask_auth(cfg.voisona.auth)
    print(json.dumps(d, ensure_ascii=False, indent=2))
    print(f"\n# path: {config_path()}")


def _cmd_set(args: argparse.Namespace) -> None:
    cfg = load_config()
    key: str = args.key
    raw: str = args.value
    try:
        backend_name, field_name = _parse_key(key)
        value = _parse_value(backend_name, field_name, raw, cfg)
    except (ValueError, KeyError) as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
    if backend_name is None:
        setattr(cfg, field_name, value)
    else:
        setattr(getattr(cfg, backend_name), field_name, value)
    save_config(cfg)
    print(f"{key} = {value!r}")


def _cmd_enable(args: argparse.Namespace) -> None:
    cfg = load_config()
    cfg.enabled = True
    save_config(cfg)
    print("TTS reading enabled.")


def _cmd_disable(args: argparse.Namespace) -> None:
    cfg = load_config()
    cfg.enabled = False
    save_config(cfg)
    print("TTS reading disabled.")


def _cmd_voices(args: argparse.Namespace) -> None:
    cfg = load_config()
    try:
        backend = get_backend(cfg)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
    try:
        voices = backend.list_voices()
    except Exception as e:
        print(f"Error listing voices: {e}", file=sys.stderr)
        sys.exit(1)
    if not voices:
        print("No voices found.")
        return
    for i, v in enumerate(voices, 1):
        langs = ", ".join(v.languages)
        ver = f"  v{v.version}" if v.version else ""
        sid = f"  [id={v.speaker_id}]" if v.speaker_id is not None else ""
        print(f"{i:3}. {v.display_name}{ver}  [{langs}]{sid}")


def _cmd_pick(args: argparse.Namespace) -> None:
    cfg = load_config()
    try:
        backend = get_backend(cfg)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
    try:
        voices = backend.list_voices()
    except Exception as e:
        print(f"Error listing voices: {e}", file=sys.stderr)
        sys.exit(1)
    if not voices:
        print("No voices found.")
        return
    for i, v in enumerate(voices, 1):
        langs = ", ".join(v.languages)
        ver = f"  v{v.version}" if v.version else ""
        sid = f"  [id={v.speaker_id}]" if v.speaker_id is not None else ""
        print(f"{i:3}. {v.display_name}{ver}  [{langs}]{sid}")
    try:
        choice = int(input("\nEnter number: "))
    except (ValueError, EOFError):
        print("Cancelled.", file=sys.stderr)
        sys.exit(1)
    if choice < 1 or choice > len(voices):
        print("Out of range.", file=sys.stderr)
        sys.exit(1)
    v = voices[choice - 1]
    if cfg.backend == "voicevox":
        cfg.voicevox.speaker_id = v.speaker_id
        cfg.voisona.voice_name = None
        cfg.voisona.voice_version = None
    else:
        cfg.voisona.voice_name = v.name
        cfg.voisona.voice_version = v.version
        cfg.voicevox.speaker_id = None
    save_config(cfg)
    print(f"Selected: {v.display_name}")


_HOOK_EVENTS = ("MessageDisplay", "PermissionRequest")


def _cmd_register(args: argparse.Namespace) -> None:
    path = _claude_settings_path()
    settings: dict = {}
    if path.exists():
        with path.open(encoding="utf-8") as f:
            settings = json.load(f)

    hooks = settings.setdefault("hooks", {})
    command: str = args.command
    registered: list[str] = []

    for event in _HOOK_EVENTS:
        entries: list = hooks.setdefault(event, [])
        already = any(
            h.get("command") == command
            for entry in entries
            for h in entry.get("hooks", [])
        )
        if not already:
            entries.append({"matcher": "", "hooks": [{"type": "command", "command": command}]})
            registered.append(event)

    if not registered:
        print("Already registered.")
        return

    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(settings, f, ensure_ascii=False, indent=2)
    print(f"Registered: {command}")


def _cmd_unregister(args: argparse.Namespace) -> None:
    path = _claude_settings_path()
    if not path.exists():
        print("Not registered.")
        return

    with path.open(encoding="utf-8") as f:
        settings = json.load(f)

    command: str = args.command
    unregistered: list[str] = []

    for event in _HOOK_EVENTS:
        entries: list = settings.get("hooks", {}).get(event, [])
        before = len(entries)
        filtered = [
            e for e in entries
            if not any(h.get("command") == command for h in e.get("hooks", []))
        ]
        if len(filtered) < before:
            settings["hooks"][event] = filtered
            unregistered.append(event)

    if not unregistered:
        print("Not registered.")
        return

    with path.open("w", encoding="utf-8") as f:
        json.dump(settings, f, ensure_ascii=False, indent=2)
    print(f"Unregistered: {command}")


def _run_cli() -> None:
    parser = argparse.ArgumentParser(prog="claude-tts-hook")
    sub = parser.add_subparsers(dest="cmd")

    p_init = sub.add_parser("init", help="Create default config")
    p_init.add_argument("--force", action="store_true", help="Overwrite existing config")

    sub.add_parser("show", help="Show config (password masked)")

    p_set = sub.add_parser("set", help="Set a config value")
    p_set.add_argument("key", help="Key to set (e.g. 'backend', 'voisona.voice_name', 'voicevox.speaker_id')")
    p_set.add_argument("value")

    sub.add_parser("enable", help="Enable TTS reading")
    sub.add_parser("disable", help="Disable TTS reading")

    sub.add_parser("voices", help="List voices from the backend")
    sub.add_parser("pick", help="Interactive voice picker")

    p_reg = sub.add_parser("register", help="Register as Claude Code hook")
    p_reg.add_argument(
        "--command",
        default="uvx claude-tts-hook",
        help="Hook command string (default: uvx claude-tts-hook)",
    )

    p_unreg = sub.add_parser("unregister", help="Remove Claude Code hook registration")
    p_unreg.add_argument(
        "--command",
        default="uvx claude-tts-hook",
        help="Hook command string to remove (default: uvx claude-tts-hook)",
    )

    args = parser.parse_args()
    if args.cmd is None:
        parser.print_help()
        sys.exit(0)

    dispatch = {
        "init": _cmd_init,
        "show": _cmd_show,
        "set": _cmd_set,
        "enable": _cmd_enable,
        "disable": _cmd_disable,
        "voices": _cmd_voices,
        "pick": _cmd_pick,
        "register": _cmd_register,
        "unregister": _cmd_unregister,
    }
    dispatch[args.cmd](args)
