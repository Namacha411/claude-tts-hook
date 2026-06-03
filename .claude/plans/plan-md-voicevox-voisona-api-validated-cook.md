# Implementation Plan — claude-tts-hook v0.1 + v0.2

## Context

Claude Code の `MessageDisplay` hook として動作する TTS パッケージを実装する。
アシスタントの発言をリアルタイムで音声合成し、ローカルの VoiSona Talk / VoiceVox エンジンで再生する。
現状は `__init__.py` の placeholder のみ存在し、pyproject.toml に依存関係も未追加。

---

## API 検証結果（実機確認）

### VoiSona Talk（port 32766）

- ベースパス: `http://localhost:32766/api/talk/v1/`  ← plan.md の `/voices` は誤り
- 認証: Basic Auth（`Authorization: Basic base64(email:password)`）
- 主要エンドポイント:

| Method | Path | 用途 |
|---|---|---|
| GET | `/api/talk/v1/voices` | 音声一覧 |
| GET | `/api/talk/v1/voices/{name}/{version}` | 音声詳細 |
| GET | `/api/talk/v1/languages` | 言語一覧 |
| POST | `/api/talk/v1/speech-syntheses` | 合成リクエスト → UUID |
| GET | `/api/talk/v1/speech-syntheses/{uuid}` | ポーリング（`state` フィールド） |
| GET | `/api/talk/v1/speech-syntheses/{uuid}/wav` | WAV 取得（memory 時のみ） |
| DELETE | `/api/talk/v1/speech-syntheses/{uuid}` | キャンセル |

- 合成リクエスト body:
```json
{
  "force_enqueue": true,
  "language": "ja_JP",
  "text": "こんにちは",
  "destination": "audio_device",
  "voice_name": "xxx",
  "voice_version": "2.0.1"
}
```
- `destination: "audio_device"` を使えば VoiSona が直接再生 → WAV ダウンロード不要
- state は `queued` → `running` → `succeeded`（または failed）
- 音声選択の優先順位: language+name+version 完全一致 → language+name → 最近使用 → language で最初

### VoiceVox（port 50021）

- 認証: なし
- 実機確認済み: `POST /audio_query?text=...&speaker=3` → AudioQuery JSON 正常返却
- 主要エンドポイント:

| Method | Path | 用途 |
|---|---|---|
| GET | `/speakers` | スピーカー一覧（style.id が synthesis の `speaker` パラメータ） |
| POST | `/audio_query?text={t}&speaker={id}` | 合成クエリ生成 |
| POST | `/synthesis?speaker={id}` body=AudioQuery | WAV バイト取得 |

- `enable_katakana_english=true`（デフォルト）でVoiceVox側が英語→カタカナ変換
- `speaker` パラメータ = `SpeakerStyle.id`（integer）、speaker_uuid ではない
- 合成はリクエストが完了次第 WAV bytes を返す（同期）

---

## 修正が必要な plan.md 記載事項

1. VoiSona の音声一覧は `GET /voices` ではなく `GET /api/talk/v1/voices`
2. VoiSona の合成は `POST /api/talk/v1/speech-syntheses`
3. config に `speaker_id: int | None` が必要（VoiceVox 用）
4. VoiceVox はデフォルトで英語カタカナ変換するので `romanize_english` は VoiSona 用のみ実用的

---

## 実装計画

### 1. pyproject.toml — 依存関係追加

```toml
dependencies = [
    "requests>=2.31",
    "fugashi[unidic-lite]",
]
```

### 2. パッケージ構造（全ファイル新規作成）

```
src/claude_tts_hook/
├── __init__.py       # main() — TTY判定でhook/CLI振り分け
├── config.py         # Config dataclass, load/save, XDG パス
├── text.py           # clean_text, split_chunks, romanize_english
├── hook.py           # MessageDisplay stdin JSON 処理
├── cli.py            # argparse サブコマンド
└── backends/
    ├── __init__.py   # get_backend(cfg) ファクトリ
    ├── base.py       # TTSBackend Protocol + VoiceInfo dataclass
    ├── voisona.py    # VoiSona Talk 実装
    └── voicevox.py   # VoiceVox 実装
```

### 3. config.py

```python
@dataclass
class Config:
    backend: str = "voisona"
    language: str = "ja_JP"
    voice_name: str | None = None
    voice_version: str | None = None
    speaker_id: int | None = None   # VoiceVox 用（plan.md に未記載だったが必要）
    auth: str | None = None          # "email:password" for VoiSona
    max_text_len: int = 500
    poll_interval: float = 0.5
    poll_timeout: float = 60.0
```

**パス解決** (`_config_path() -> Path`):
1. `$XDG_CONFIG_HOME/claude-tts-hook/config.json`
2. なければ `~/.config/claude-tts-hook/config.json`
3. Windows で上記が使えない場合 `%APPDATA%/claude-tts-hook/config.json`

### 4. text.py

- `clean_text(text: str) -> str`: Markdown 除去（コードブロック、ヘッダ、リンク、太字等）
- `split_chunks(text: str, max_len: int) -> list[str]`: 句点・改行で分割し max_len 以内にまとめる
- `romanize_english(text: str) -> str`: ASCII 語をカタカナ変換（fugashi でトークナイズ → 英字トークンをカナ辞書 or unidic の読みで変換）

### 5. backends/base.py

```python
@dataclass
class VoiceInfo:
    name: str           # API で使う識別子
    display_name: str   # 表示名
    languages: list[str]
    version: str
    speaker_id: int | None = None  # VoiceVox style.id

class TTSBackend(Protocol):
    def speak(self, text: str) -> None: ...
    def list_voices(self) -> list[VoiceInfo]: ...
```

### 6. backends/voisona.py

```
BASE = "http://localhost:32766/api/talk/v1"

speak(text):
  chunks = split_chunks(clean_text(romanize_english(text)), cfg.max_text_len)
  for chunk in chunks:
    r = POST /speech-syntheses {force_enqueue:true, language, text:chunk,
                                destination:"audio_device",
                                voice_name, voice_version}
    uuid = r.json()["uuid"]  # ← 実際のフィールド名は要確認
    deadline = time.time() + poll_timeout
    while time.time() < deadline:
      s = GET /speech-syntheses/{uuid} → .json()["state"]
      if s == "succeeded": break
      if s == "failed": raise RuntimeError(...)
      time.sleep(poll_interval)

list_voices():
  r = GET /api/talk/v1/voices (Basic Auth)
  return [VoiceInfo(name=v["name"], display_name=v.get("display_name", v["name"]),
                    languages=v["languages"], version=v["version"])
          for v in r.json()]
```

### 7. backends/voicevox.py

```
BASE = "http://localhost:50021"

speak(text):
  chunks = split_chunks(clean_text(text), max_len=1000)  # VoiceVox は文字数制限緩め
  for chunk in chunks:
    query = POST /audio_query?text={chunk}&speaker={speaker_id}
    wav = POST /synthesis?speaker={speaker_id} body=query.json()
    # Windows: winsound.PlaySound(wav.content, winsound.SND_MEMORY)
    # 他OS: tempfile → subprocess (ffplay/aplay/afplay)

list_voices():
  speakers = GET /speakers → json
  result = []
  for sp in speakers:
    for style in sp["styles"]:
      if style["type"] == "talk":
        result.append(VoiceInfo(
          name=f"{sp['name']}/{style['name']}",
          display_name=f"{sp['name']} - {style['name']}",
          languages=["ja_JP"],
          version=sp["version"],
          speaker_id=style["id"]
        ))
  return result
```

**再生実装**（Windows-first、クロスプラットフォーム対応）:
```python
import sys, winsound, tempfile, subprocess, os

def _play_wav(wav_bytes: bytes) -> None:
    if sys.platform == "win32":
        winsound.PlaySound(wav_bytes, winsound.SND_MEMORY)
    else:
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
            f.write(wav_bytes)
            tmp = f.name
        try:
            player = "afplay" if sys.platform == "darwin" else "aplay"
            subprocess.run([player, tmp], check=True)
        finally:
            os.unlink(tmp)
```

### 8. backends/__init__.py

```python
def get_backend(cfg: Config) -> TTSBackend:
    if cfg.backend == "voisona":
        return VoisonaBackend(cfg)
    elif cfg.backend == "voicevox":
        return VoicevoxBackend(cfg)
    raise ValueError(f"Unknown backend: {cfg.backend}")
```

### 9. hook.py — MessageDisplay stdin 処理

Claude Code `MessageDisplay` hook の stdin JSON 構造:
```json
{
  "session_id": "...",
  "hook_name": "MessageDisplay",
  "role": "assistant",
  "message": "..."   // もしくは content フィールド
}
```

README の "no transcript parsing needed" から、メッセージ本文が stdin JSON に直接含まれる。

```python
def _run_hook() -> None:
    data = json.load(sys.stdin)
    role = data.get("role", "")
    if role != "assistant":
        return  # user/tool メッセージは無視
    # テキスト抽出: "message" or "content" (str or list[{type,text}])
    text = _extract_text(data)
    if not text.strip():
        return
    cfg = load_config()
    backend = get_backend(cfg)
    backend.speak(text)
```

### 10. cli.py — サブコマンド

- `init [--force]`: デフォルト Config を保存（既存があれば --force 必須）
- `show`: config 表示（auth の password 部分を `***` でマスク）
- `set KEY VALUE`: 型変換して cfg[key] を更新・保存（"null" → None）
- `voices`: `backend.list_voices()` を表示
- `pick`: 番号付きリストから選択 → voice_name/voice_version or speaker_id を config に保存

### 11. __init__.py — エントリーポイント

```python
def main() -> None:
    if sys.stdin.isatty() or len(sys.argv) > 1:
        from .cli import _run_cli
        _run_cli()
    else:
        from .hook import _run_hook
        _run_hook()
```

---

## 実装順序

1. `pyproject.toml` — 依存追加 (`requests`, `fugashi[unidic-lite]`)
2. `backends/base.py` — VoiceInfo, TTSBackend Protocol
3. `config.py` — Config dataclass + load/save + _config_path()
4. `text.py` — clean_text, split_chunks, romanize_english
5. `backends/voisona.py` — speak (audio_device destination), list_voices
6. `backends/voicevox.py` — speak (audio_query + synthesis + _play_wav), list_voices
7. `backends/__init__.py` — get_backend factory
8. `hook.py` — stdin JSON 処理
9. `cli.py` — 全サブコマンド
10. `__init__.py` — main() エントリーポイント更新

---

## 検証方法

```sh
# 依存インストール
uv sync

# config 初期化
uv run claude-tts-hook init

# VoiceVox 音声一覧 + pick
uv run claude-tts-hook voices
uv run claude-tts-hook pick

# VoiceVox で実際に発話テスト（hookとして stdin に JSON を流す）
echo '{"role":"assistant","message":"こんにちは、テストです"}' | uv run claude-tts-hook

# VoiSona に切り替えてテスト
uv run claude-tts-hook set backend voisona
uv run claude-tts-hook set auth "email:password"
echo '{"role":"assistant","message":"VoiSona のテストです"}' | uv run claude-tts-hook

# config 確認（パスワードマスク確認）
uv run claude-tts-hook show

# set KEY VALUE の型変換テスト
uv run claude-tts-hook set max_text_len 300
uv run claude-tts-hook set voice_name null
```

---

## 未確定事項（実装時に確認）

- VoiSona の `/speech-syntheses` レスポンスの UUID フィールド名（`uuid`, `id` など）
- VoiSona の `GET /voices` レスポンスの実際のフィールド構造
- `MessageDisplay` stdin JSON の正確なフィールド名（`message` or `content` or `text`）

これらは実装時に実際の API レスポンスを見て調整する。
