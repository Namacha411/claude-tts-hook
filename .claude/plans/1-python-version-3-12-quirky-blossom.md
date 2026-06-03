# Plan: Python 3.12 upgrade + Hook investigation + English→Katakana

## Context

3つの独立したタスク:
1. Python 3.10.6 → 3.12 へのバージョンアップ（設定ファイルのみ）
2. MessageDisplay hook の実挙動調査と途中停止/ラグバグの修正
3. 英語→カタカナ変換の実装（VoiSona 用）

---

## Task 1: Python 3.12 upgrade

### 変更ファイル
- `.python-version`: `3.10.6` → `3.12`
- `pyproject.toml` L9: `requires-python = ">=3.10.6"` → `requires-python = ">=3.12"`

### 判断事項
- `from __future__ import annotations` は**残す**（PEP 563、Python 3.13 以降で標準化予定）
- コードの変更は不要。`uv sync` で venv を再作成するだけ

---

## Task 2: 途中停止バグの修正

### 根本原因（コード調査済み）

**最有力: Bug A — `state == "succeeded"` のハードコード**
`voisona.py:50` の `_wait()` が VoiSona API の実際のレスポンス state 名と一致しない場合、
すべてのチャンクが 60 秒タイムアウト → `TimeoutError` → `hook.py:44` の try-except に飲み込まれて無音で停止。

**次点: Bug B — UUID フィールド名のミスマッチ**
`voisona.py:38-41` が `"uuid"`, `"id"`, `"request_id"` の順で探すが、
実際のフィールド名が違えば `RuntimeError` → 同様に無音停止。

**補強: Bug C — 例外の無音飲み込み**
`hook.py:42-45` の `except Exception` が stderr にプリントするだけで再 raise しない。
エラーが起きても発話が単に止まるだけで、ユーザーには何も分からない。

### 修正方針

#### Step 1: デバッグログ追加（調査用）

`Config` に `debug: bool = False` を追加し、`hook.py` で raw JSON を記録。
`voisona.py` の `_wait()` でも実際の state 名を記録して原因を特定する。

```python
# config.py に追加
debug: bool = False

# hook.py の _run_hook() 先頭
if cfg.debug:
    log_dir = Path.home() / ".cache" / "claude-tts-hook"
    log_dir.mkdir(parents=True, exist_ok=True)
    (log_dir / "debug.log").open("a").write(
        f"[{datetime.now().isoformat()}] {json.dumps(data, ensure_ascii=False)[:800]}\n"
    )

# voisona.py の _wait() 内、state 取得後
if self._cfg.debug:
    print(f"[tts-hook debug] uuid={uuid} state={state!r}", file=sys.stderr)
```

`claude-tts-hook set debug true` で有効化できるようにする。

#### Step 2: state 名の柔軟化

```python
# voisona.py _wait() を修正
_SUCCESS_STATES = frozenset({"succeeded", "success", "complete", "completed", "done", "finished"})
_FAILURE_STATES = frozenset({"failed", "error", "cancelled", "canceled"})

# ...
state = r.json().get("state", "")
if state in _SUCCESS_STATES:
    return
if state in _FAILURE_STATES:
    raise RuntimeError(f"VoiSona synthesis failed: state={state!r}, uuid={uuid}")
```

#### Step 3: hook.py の role 抽出と JSON 構造対応

現在 `data.get("role", "")` だが、Claude Code の実際の JSON 構造が不明なため、
ネスト構造にも対応する（デバッグで確認後に本確定）。

```python
def _extract_role_and_text(data: dict) -> tuple[str, str]:
    # パターン1: フラット構造 {role, content, ...}
    role = data.get("role", "")
    raw = data.get("content") or data.get("message") or data.get("text") or ""

    # パターン2: ネスト構造 {message: {role, content, ...}}
    if not role and isinstance(data.get("message"), dict):
        nested = data["message"]
        role = nested.get("role", "")
        raw = nested.get("content") or nested.get("text") or raw

    text = _parse_content(raw)
    return role, text

def _parse_content(raw) -> str:
    if isinstance(raw, str):
        return raw
    if isinstance(raw, list):
        parts = [b["text"] for b in raw if isinstance(b, dict) and b.get("type") == "text"]
        return "\n".join(parts)
    return str(raw) if raw else ""
```

### ラグについて

`uvx` による毎回のプロセス起動コスト（~0.5–2s）が原因。
今回のスコープでは**構造的な制約として記録するのみ**（daemon 化は v0.4 以降で検討）。

---

## Task 3: 英語→カタカナ変換

### ライブラリ選定: `e2k`

| ライブラリ | アプローチ | 品質 | 依存 | 維持状況 |
|---|---|---|---|---|
| **`e2k`** ✅ | ML（RNN）| 高 | numpy | 活発（2025/03）|
| `jaconv` | 文字変換ユーティリティ | 中（文字単位） | なし | 活発（2026/02）|
| 辞書 + LETTER_MAP | ルールベース | 既知語のみ高 | なし | n/a |

**採用理由**: 手書き辞書なしで任意の英単語・技術用語を高品質にカタカナ変換できる。
numpy 依存は増えるが、モデルファイルは `e2k` パッケージに同梱されており追加 DL 不要。

### `e2k` の使い方

```python
from e2k import C2KConverter  # character-to-katakana
conv = C2KConverter()
conv("GitHub")    # → "ギットハブ" など
conv("docker")    # → "ドッカー"
conv("API")       # → "エーピーアイ"（大文字列は頭字語として処理）
```

P2K (phoneme-to-katakana) モデルは CMUdict 経由でより高精度だが、
追加で `g2p_en` が必要なため、まず **C2K** で実装し品質を確認する。

### 新規ファイル: `src/claude_tts_hook/katakana.py`

```python
from __future__ import annotations

import re
from functools import lru_cache

_ENGLISH_WORD = re.compile(r"\b[a-zA-Z]{2,}\b")

@lru_cache(maxsize=1)
def _get_converter():
    from e2k import C2KConverter
    return C2KConverter()

def to_katakana(text: str) -> str:
    """英単語をカタカナに変換する（VoiSona 用）。e2k C2K モデルを使用。"""
    conv = _get_converter()
    return _ENGLISH_WORD.sub(lambda m: conv(m.group(0)), text)
```

`lru_cache` でモデルを初回ロード後にキャッシュし、複数チャンクでも 1 回だけ初期化する。

### 統合先

`voisona.py:57-58` の `speak()` のみ（VoiceVox は不要）:

```python
# voisona.py
from ..katakana import to_katakana

def speak(self, text: str) -> None:
    text = to_katakana(romanize_english(clean_text(text)))
    ...
```

### 依存追加

`pyproject.toml` に `e2k>=0.1` を追加（numpy は e2k の依存として自動解決）。

---

## 実装順序

1. **Task 1**: `.python-version` + `pyproject.toml` → `uv sync`
2. **Task 2 Step 1**: デバッグログ追加（`config.py` + `hook.py` + `voisona.py`）
3. **Task 2 Step 2**: `_wait()` の state 柔軟化 + `_extract_role_and_text` 修正
4. **Task 3**: `jaconv` 追加 → `katakana.py` 作成 → `voisona.py` 統合

## 検証方法

- `echo '{"role":"assistant","content":"Hello from GitHub API and Docker."}' | python -m claude_tts_hook` で発話
- `claude-tts-hook set debug true` → Claude Code でメッセージ送信 → `~/.cache/claude-tts-hook/debug.log` に JSON 確認
- VoiSona 起動状態で `_wait()` の state ログを確認し state 名を特定
- カタカナ変換: `python -c "from claude_tts_hook.katakana import to_katakana; print(to_katakana('GitHub API and Docker'))"` → `ギットハブ エーピーアイ and ドッカー`
