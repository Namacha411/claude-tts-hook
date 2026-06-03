from __future__ import annotations

from ..config import Config
from .base import TTSBackend, VoiceInfo
from .voisona import VoisonaBackend
from .voicevox import VoicevoxBackend

__all__ = ["TTSBackend", "VoiceInfo", "get_backend"]


def get_backend(cfg: Config) -> TTSBackend:
    if cfg.backend == "voisona":
        return VoisonaBackend(cfg)
    if cfg.backend == "voicevox":
        return VoicevoxBackend(cfg)
    raise ValueError(f"Unknown backend: {cfg.backend!r}. Choose 'voisona' or 'voicevox'.")
