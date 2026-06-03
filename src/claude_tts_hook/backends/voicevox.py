from __future__ import annotations

import json
import subprocess
import sys
import tempfile

import requests

from ..config import Config
from ..text import clean_text, romanize_english, split_chunks
from .base import VoiceInfo

_BASE = "http://localhost:50021"
_CHUNK_MAX = 1000

# デタッチプロセス内で実行する合成・再生スクリプト
_PLAYER_SCRIPT = """\
import sys, json, requests, tempfile, os
chunks = json.loads(sys.argv[1])
speaker = int(sys.argv[2])
sess = requests.Session()
sess.trust_env = False
for chunk in chunks:
    try:
        qr = sess.post("http://localhost:50021/audio_query",
                       params={"text": chunk, "speaker": speaker,
                               "enable_katakana_english": True},
                       timeout=30)
        qr.raise_for_status()
        wr = sess.post("http://localhost:50021/synthesis",
                       params={"speaker": speaker}, json=qr.json(), timeout=60)
        wr.raise_for_status()
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
            f.write(wr.content)
            tmp = f.name
        if sys.platform == "win32":
            import winsound
            winsound.PlaySound(tmp, winsound.SND_FILENAME)
        elif sys.platform == "darwin":
            import subprocess as sp
            sp.run(["afplay", tmp], check=True)
        else:
            import subprocess as sp
            sp.run(["aplay", tmp], check=True)
        os.unlink(tmp)
    except Exception:
        pass
"""


class VoicevoxBackend:
    def __init__(self, cfg: Config) -> None:
        self._cfg = cfg
        self._session = requests.Session()
        self._session.trust_env = False

    def speak(self, text: str) -> None:
        chunks = [
            c for c in split_chunks(romanize_english(clean_text(text)), _CHUNK_MAX)
            if c.strip()
        ]
        if not chunks:
            return
        kwargs: dict = dict(
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        if sys.platform == "win32":
            kwargs["creationflags"] = subprocess.DETACHED_PROCESS | subprocess.CREATE_NO_WINDOW
        else:
            kwargs["start_new_session"] = True
        subprocess.Popen(
            [sys.executable, "-c", _PLAYER_SCRIPT,
             json.dumps(chunks), str(self._cfg.speaker_id)],
            **kwargs,
        )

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
