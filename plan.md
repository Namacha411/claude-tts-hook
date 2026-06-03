# Implementation Plan

## Goal

`uvx claude-tts-hook` で動く Claude Code 用 TTS hook パッケージ。
Voisona Talk と VoiceVox を v1 でサポートし、PyPI に公開する。

---

## Package structure

```
src/claude_tts_hook/
├── __init__.py          # main() エントリーポイント
├── config.py            # Config dataclass, load/save, CLI set/show/init
├── text.py              # clean_text, split_chunks, romanize_english
├── hook.py              # _run_hook() — stdin JSON 処理
├── cli.py               # _run_cli() — argparse サブコマンド
└── backends/
    ├── __init__.py      # get_backend(cfg) ファクトリ
    ├── base.py          # TTSBackend Protocol (speak, list_voices)
    ├── voisona.py       # Voisona Talk 実装
    └── voicevox.py      # VoiceVox 実装
```

---

## Backend Protocol

```python
class TTSBackend(Protocol):
    def speak(self, text: str) -> None: ...
    def list_voices(self) -> list[VoiceInfo]: ...
```

`VoiceInfo` は `name`, `display_name`, `languages`, `version` を持つ dataclass。

---

## Config

場所: `~/.config/claude-tts-hook/config.json`  
（`$XDG_CONFIG_HOME` 対応、Windows は `%APPDATA%` フォールバック）

```json
{
  "backend": "voisona",
  "language": "ja_JP",
  "voice_name": null,
  "voice_version": null,
  "auth": null,
  "max_text_len": 500,
  "poll_interval": 0.5,
  "poll_timeout": 60.0
}
```

`auth` は Voisona の Basic 認証用（`user:password`）。VoiceVox は不要。

---

## Backend 差分

|  | Voisona Talk | VoiceVox |
|---|---|---|
| ポート | 32766 | 50021 |
| 認証 | Basic auth | なし |
| 合成フロー | POST → UUID ポーリング | POST /audio_query + POST /synthesis（同期）|
| 音声選択 | `voice_name` + `voice_version` | `speaker` (int) |
| 音声一覧 | GET /voices | GET /speakers |
| テキスト上限 | 500 文字 | 制限なし（実用上は分割推奨）|

---

## CLI サブコマンド

```
claude-tts-hook init [--force]    # デフォルト config 生成
claude-tts-hook show              # config 表示（パスワードマスク）
claude-tts-hook set KEY VALUE     # 値を更新（null でクリア）
claude-tts-hook voices            # バックエンドから音声一覧取得
claude-tts-hook pick              # 番号選択でボイスを config に保存
```

---

## pyproject.toml

```toml
[project]
name = "claude-tts-hook"
version = "0.1.0"
requires-python = ">=3.10"
dependencies = [
    "requests>=2.31",
    "fugashi[unidic-lite]",
]

[project.scripts]
claude-tts-hook = "claude_tts_hook:main"
```

---

## Milestones

### v0.1 — Voisona バックエンド（dotfiles からの移植）
- [ ] パッケージ構造セットアップ
- [ ] `config.py` — Config dataclass, XDG パス対応
- [ ] `text.py` — clean_text / split_chunks / romanize_english 移植
- [ ] `backends/voisona.py` — 既存 speak() / list_voices() 移植
- [ ] `hook.py` — stdin 処理移植
- [ ] `cli.py` — init / show / set / voices / pick
- [ ] `uvx claude-tts-hook` で動作確認

### v0.2 — VoiceVox バックエンド
- [ ] `backends/voicevox.py` 実装
- [ ] `backends/__init__.py` の `get_backend()` ファクトリ
- [ ] `config.set backend voicevox` で切り替え動作確認

### v0.3 — PyPI 公開
- [ ] README 整備
- [ ] `.gitignore`, `LICENSE` 追加
- [ ] GitHub Actions で PyPI publish ワークフロー
- [ ] `uv tool install claude-tts-hook` 動作確認
