from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path


@dataclass
class VoisonaConfig:
    language: str = "ja_JP"
    voice_name: str | None = None
    voice_version: str | None = None
    auth: str | None = None
    poll_interval: float = 0.5
    poll_timeout: float = 60.0


@dataclass
class VoicevoxConfig:
    speaker_id: int | None = None


@dataclass
class Config:
    backend: str = "voisona"
    max_text_len: int = 500
    debug: bool = False
    enabled: bool = True
    voisona: VoisonaConfig = field(default_factory=VoisonaConfig)
    voicevox: VoicevoxConfig = field(default_factory=VoicevoxConfig)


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


_VOISONA_KEYS = {"language", "voice_name", "voice_version", "auth", "poll_interval", "poll_timeout"}
_VOICEVOX_KEYS = {"speaker_id"}
_FLAT_KEYS = _VOISONA_KEYS | _VOICEVOX_KEYS


def _migrate(data: dict) -> Config:
    voisona_data = {k: data[k] for k in _VOISONA_KEYS if k in data}
    voicevox_data = {k: data[k] for k in _VOICEVOX_KEYS if k in data}
    return Config(
        backend=data.get("backend", "voisona"),
        max_text_len=data.get("max_text_len", 500),
        debug=data.get("debug", False),
        enabled=data.get("enabled", True),
        voisona=VoisonaConfig(**voisona_data),
        voicevox=VoicevoxConfig(**voicevox_data),
    )


def _dict_to_config(data: dict) -> Config:
    voisona_data = data.get("voisona", {})
    voicevox_data = data.get("voicevox", {})
    return Config(
        backend=data.get("backend", "voisona"),
        max_text_len=data.get("max_text_len", 500),
        debug=data.get("debug", False),
        enabled=data.get("enabled", True),
        voisona=VoisonaConfig(**{k: v for k, v in voisona_data.items() if k in VoisonaConfig.__dataclass_fields__}),
        voicevox=VoicevoxConfig(**{k: v for k, v in voicevox_data.items() if k in VoicevoxConfig.__dataclass_fields__}),
    )


def load_config() -> Config:
    path = _config_path()
    if not path.exists():
        return Config()
    with path.open(encoding="utf-8") as f:
        data = json.load(f)
    if any(k in data for k in _FLAT_KEYS):
        cfg = _migrate(data)
        save_config(cfg)
        return cfg
    return _dict_to_config(data)


def save_config(cfg: Config) -> None:
    path = _config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(asdict(cfg), f, ensure_ascii=False, indent=2)


def config_path() -> Path:
    return _config_path()
