from __future__ import annotations

import re
from functools import lru_cache
from typing import Final

# e2k が誤変換する技術用語・固有名詞の上書き辞書
_OVERRIDES: Final[dict[str, str]] = {
    # 言語・ランタイム
    "python": "パイソン",
    "javascript": "ジャバスクリプト",
    "typescript": "タイプスクリプト",
    "golang": "ゴーラング",
    "kotlin": "コトリン",
    "swift": "スウィフト",
    "elixir": "エリクサー",
    "haskell": "ハスケル",
    # ツール・フレームワーク
    "github": "ギットハブ",
    "gitlab": "ギットラボ",
    "numpy": "ナンパイ",
    "pytest": "パイテスト",
    "django": "ジャンゴ",
    "flask": "フラスク",
    "fastapi": "ファストエーピーアイ",
    "kubernetes": "クベルネテス",
    "ansible": "アンシブル",
    "terraform": "テラフォーム",
    # 頭字語・略語（e2k が文字単位で誤読するもの）
    "api": "エーピーアイ",
    "json": "ジェイソン",
    "html": "エイチティーエムエル",
    "css": "シーエスエス",
    "url": "ユーアールエル",
    "uri": "ユーアールアイ",
    "http": "エイチティーティーピー",
    "https": "エイチティーティーピーエス",
    "sql": "エスキューエル",
    "ssh": "エスエスエイチ",
    "ssl": "エスエスエル",
    "tls": "ティーエルエス",
    "ai": "エーアイ",
    "ml": "エムエル",
    "ui": "ユーアイ",
    "ux": "ユーエックス",
    "ci": "シーアイ",
    "cd": "シーディー",
    "aws": "エーダブリューエス",
    "gcp": "ジーシーピー",
    "ide": "アイディーイー",
    "cli": "シーエルアイ",
    "sdk": "エスディーケー",
    "llm": "エルエルエム",
    "rag": "ラグ",
    "gpu": "ジーピーユー",
    "cpu": "シーピーユー",
    "ram": "ラム",
    "orm": "オーアールエム",
    "jwt": "ジェーダブリュティー",
    "oauth": "オーオース",
    "cors": "コルス",
}

_ENGLISH_WORD = re.compile(r"\b[a-zA-Z]{2,}\b")


@lru_cache(maxsize=1)
def _get_converter():
    from e2k import C2K  # type: ignore[import]
    return C2K()


def _convert_word(word: str) -> str:
    lower = word.lower()
    if lower in _OVERRIDES:
        return _OVERRIDES[lower]
    return _get_converter()(word)


def to_katakana(text: str) -> str:
    """英単語をカタカナに変換する（VoiSona 用）。

    上書き辞書で既知の技術用語を変換し、未知語は e2k C2K モデルにフォールバックする。
    """
    return _ENGLISH_WORD.sub(lambda m: _convert_word(m.group(0)), text)
