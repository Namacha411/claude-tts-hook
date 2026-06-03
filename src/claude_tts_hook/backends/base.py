from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol


@dataclass
class VoiceInfo:
    name: str
    display_name: str
    languages: list[str]
    version: str
    speaker_id: int | None = None


class TTSBackend(Protocol):
    def speak(self, text: str) -> None: ...
    def list_voices(self) -> list[VoiceInfo]: ...
