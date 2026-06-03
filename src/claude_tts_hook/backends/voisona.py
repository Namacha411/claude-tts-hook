from __future__ import annotations

import sys
import time
from typing import Final

import requests

from ..config import Config
from ..katakana import to_katakana
from ..text import clean_text, romanize_english, split_chunks
from .base import VoiceInfo

_BASE: Final = "http://localhost:32766/api/talk/v1"

_SUCCESS_STATES: Final = frozenset(
    {"succeeded", "success", "complete", "completed", "done", "finished"}
)
_FAILURE_STATES: Final = frozenset(
    {"failed", "error", "cancelled", "canceled"}
)


class VoisonaBackend:
    def __init__(self, cfg: Config) -> None:
        self._cfg = cfg
        self._session = requests.Session()
        if cfg.voisona.auth:
            user, _, password = cfg.voisona.auth.partition(":")
            self._session.auth = (user, password)

    def _post_synthesis(self, text: str) -> str:
        body: dict = {
            "force_enqueue": True,
            "language": self._cfg.voisona.language,
            "text": text,
            "destination": "audio_device",
        }
        if self._cfg.voisona.voice_name:
            body["voice_name"] = self._cfg.voisona.voice_name
        if self._cfg.voisona.voice_version:
            body["voice_version"] = self._cfg.voisona.voice_version
        r = self._session.post(f"{_BASE}/speech-syntheses", json=body, timeout=10)
        r.raise_for_status()
        data = r.json()
        for key in ("uuid", "id", "request_id", "synthesis_id", "task_id"):
            if key in data:
                return data[key]
        raise RuntimeError(f"UUID field not found in response: {data}")

    def _wait(self, uuid: str) -> None:
        cfg = self._cfg
        deadline = time.monotonic() + cfg.voisona.poll_timeout
        while time.monotonic() < deadline:
            r = self._session.get(f"{_BASE}/speech-syntheses/{uuid}", timeout=10)
            r.raise_for_status()
            state = r.json().get("state", "")
            if cfg.debug:
                print(f"[tts-hook debug] uuid={uuid} state={state!r}", file=sys.stderr)
            if state in _SUCCESS_STATES:
                return
            if state in _FAILURE_STATES:
                raise RuntimeError(f"VoiSona synthesis failed: state={state!r}, uuid={uuid}")
            time.sleep(cfg.voisona.poll_interval)
        raise TimeoutError(f"VoiSona synthesis timed out after {cfg.voisona.poll_timeout}s")

    def speak(self, text: str) -> None:
        text = to_katakana(romanize_english(clean_text(text)))
        chunks = split_chunks(text, self._cfg.max_text_len)
        for chunk in chunks:
            if not chunk.strip():
                continue
            uuid = self._post_synthesis(chunk)
            self._wait(uuid)

    def list_voices(self) -> list[VoiceInfo]:
        r = self._session.get(f"{_BASE}/voices", timeout=10)
        r.raise_for_status()
        data = r.json()
        if self._cfg.debug:
            print(f"[tts-hook debug] voices raw: {data!r}", file=sys.stderr)
        if isinstance(data, dict):
            for val in data.values():
                if isinstance(val, list):
                    data = val
                    break
            else:
                data = []
        lang = self._cfg.voisona.language
        result = []
        for v in data:
            if isinstance(v, str):
                result.append(VoiceInfo(
                    name=v,
                    display_name=v,
                    languages=[lang],
                    version="",
                ))
            else:
                name = v.get("voice_name", v.get("name", ""))
                version = v.get("voice_version", v.get("version", ""))
                langs = v.get("languages", [lang])
                display_names: list = v.get("display_names", [])
                display_name = next(
                    (dn.get("name", "") for dn in display_names if dn.get("language") == lang),
                    display_names[0].get("name", name) if display_names else v.get("display_name", name),
                )
                result.append(VoiceInfo(
                    name=name,
                    display_name=display_name,
                    languages=langs if isinstance(langs, list) else [langs],
                    version=version,
                ))
        return result
