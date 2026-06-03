from __future__ import annotations

import os
import subprocess
import sys
import tempfile

import requests

from ..config import Config
from ..text import clean_text, split_chunks
from .base import VoiceInfo

_BASE = "http://localhost:50021"
_CHUNK_MAX = 1000


class VoicevoxBackend:
    def __init__(self, cfg: Config) -> None:
        self._cfg = cfg
        self._session = requests.Session()

    def _synthesize(self, text: str) -> bytes:
        speaker = self._cfg.speaker_id
        if speaker is None:
            raise RuntimeError("speaker_id is not set. Run: claude-tts-hook pick")
        query_r = self._session.post(
            f"{_BASE}/audio_query",
            params={"text": text, "speaker": speaker, "enable_katakana_english": True},
            timeout=30,
        )
        query_r.raise_for_status()
        wav_r = self._session.post(
            f"{_BASE}/synthesis",
            params={"speaker": speaker},
            json=query_r.json(),
            timeout=60,
        )
        wav_r.raise_for_status()
        return wav_r.content

    def speak(self, text: str) -> None:
        chunks = split_chunks(clean_text(text), _CHUNK_MAX)
        for chunk in chunks:
            if not chunk.strip():
                continue
            wav = self._synthesize(chunk)
            _play_wav(wav)

    def list_voices(self) -> list[VoiceInfo]:
        r = self._session.get(f"{_BASE}/speakers", timeout=10)
        r.raise_for_status()
        result = []
        for sp in r.json():
            for style in sp.get("styles", []):
                if style.get("type", "talk") != "talk":
                    continue
                result.append(VoiceInfo(
                    name=f"{sp['name']}/{style['name']}",
                    display_name=f"{sp['name']} - {style['name']}",
                    languages=["ja_JP"],
                    version=sp.get("version", ""),
                    speaker_id=style["id"],
                ))
        return result


def _play_wav(wav_bytes: bytes) -> None:
    if sys.platform == "win32":
        import winsound
        winsound.PlaySound(wav_bytes, winsound.SND_MEMORY)
        return
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
        f.write(wav_bytes)
        tmp = f.name
    try:
        player = "afplay" if sys.platform == "darwin" else "aplay"
        subprocess.run([player, tmp], check=True, capture_output=True)
    finally:
        os.unlink(tmp)
