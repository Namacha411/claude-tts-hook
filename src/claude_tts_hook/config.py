from __future__ import annotations

import os
import tomllib
from dataclasses import asdict, dataclass, field
from pathlib import Path

import tomli_w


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
    debug: bool | None = None
    enabled: bool = True
    voisona: VoisonaConfig = field(default_factory=VoisonaConfig)
    voicevox: VoicevoxConfig = field(default_factory=VoicevoxConfig)


def _config_path() -> Path:
    xdg = os.environ.get("XDG_CONFIG_HOME")
    if xdg:
        return Path(xdg) / "claude-tts-hook" / "config.toml"
    home_config = Path.home() / ".config" / "claude-tts-hook" / "config.toml"
    if home_config.parent.exists() or os.name != "nt":
        return home_config
    appdata = os.environ.get("APPDATA")
    if appdata:
        return Path(appdata) / "claude-tts-hook" / "config.toml"
    return home_config


def _dict_to_config(data: dict) -> Config:
    voisona_data = data.get("voisona", {})
    voicevox_data = data.get("voicevox", {})
    return Config(
        backend=data.get("backend", "voisona"),
        max_text_len=data.get("max_text_len", 500),
        debug=data.get("debug"),
        enabled=data.get("enabled", True),
        voisona=VoisonaConfig(**{k: v for k, v in voisona_data.items() if k in VoisonaConfig.__dataclass_fields__}),
        voicevox=VoicevoxConfig(**{k: v for k, v in voicevox_data.items() if k in VoicevoxConfig.__dataclass_fields__}),
    )


def strip_none(d: dict) -> dict:
    return {
        k: strip_none(v) if isinstance(v, dict) else v
        for k, v in d.items() if v is not None
    }


def load_config() -> Config:
    path = _config_path()
    if not path.exists():
        return Config()
    with path.open("rb") as f:
        data = tomllib.load(f)
    return _dict_to_config(data)


def save_config(cfg: Config, *, only_backend: str | None = None) -> None:
    path = _config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    d = strip_none(asdict(cfg))
    if only_backend is not None:
        for name in ("voisona", "voicevox"):
            if name != only_backend:
                d.pop(name, None)
    with path.open("wb") as f:
        tomli_w.dump(d, f)


def config_path() -> Path:
    return _config_path()
