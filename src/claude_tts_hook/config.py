from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path


@dataclass
class Config:
    backend: str = "voisona"
    language: str = "ja_JP"
    voice_name: str | None = None
    voice_version: str | None = None
    speaker_id: int | None = None
    auth: str | None = None
    max_text_len: int = 500
    poll_interval: float = 0.5
    poll_timeout: float = 60.0
    debug: bool = False


def _config_path() -> Path:
    xdg = os.environ.get("XDG_CONFIG_HOME")
    if xdg:
        return Path(xdg) / "claude-tts-hook" / "config.json"
    home_config = Path.home() / ".config" / "claude-tts-hook" / "config.json"
    if home_config.parent.exists() or os.name != "nt":
        return home_config
    appdata = os.environ.get("APPDATA")
    if appdata:
        return Path(appdata) / "claude-tts-hook" / "config.json"
    return home_config


def load_config() -> Config:
    path = _config_path()
    if not path.exists():
        return Config()
    with path.open(encoding="utf-8") as f:
        data = json.load(f)
    return Config(**{k: v for k, v in data.items() if k in Config.__dataclass_fields__})


def save_config(cfg: Config) -> None:
    path = _config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(asdict(cfg), f, ensure_ascii=False, indent=2)


def config_path() -> Path:
    return _config_path()
