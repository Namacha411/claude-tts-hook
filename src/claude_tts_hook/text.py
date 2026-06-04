from __future__ import annotations

import re


_CODE_BLOCK = re.compile(r"```[\s\S]*?```")
_INLINE_CODE = re.compile(r"`([^`\n]+)`")
_HEADING = re.compile(r"^#{1,6}\s+", re.MULTILINE)
_LINK = re.compile(r"\[([^\]]+)\]\([^)]+\)")
_IMAGE = re.compile(r"!\[([^\]]*)\]\([^)]+\)")
_BOLD_ITALIC = re.compile(r"\*{1,3}([^*\n]+)\*{1,3}|_{1,3}([^_\n]+)_{1,3}")
_HORIZONTAL_RULE = re.compile(r"^[-*_]{3,}\s*$", re.MULTILINE)
_HTML_TAG = re.compile(r"<[^>]+>")
_EXCESS_BLANK = re.compile(r"\n{3,}")
# 絵文字・記号 (U+2000-U+2BFF を一範囲でカバー: 矢印・数学記号・ボックス描画・各種記号含む)
_EMOJI = re.compile(
    "[ -⯿"         # General Punctuation ... Misc Symbols & Arrows
    "︀-️"          # Variation Selectors
    "‍"                 # Zero Width Joiner
    "\U00010000-\U0010FFFF]+"  # 補助多言語面
)
# en-dash (–) / em-dash (—) は削除すると前後の単語がつながるため空白へ変換
_DASH = re.compile(r"[–—]")

# camelCase / PascalCase → spaced words
_CAMEL = re.compile(r"([a-z])([A-Z])")
# snake_case / kebab-case
_SNAKE_KEBAB = re.compile(r"[_-]+")

_SENT_SPLIT = re.compile(r"(?<=[。！？\n])\s*")
_SENT_SPLIT_FALLBACK = re.compile(r"(?<=[.!?])\s+")


def clean_text(text: str) -> str:
    text = _IMAGE.sub(r"\1", text)
    text = _CODE_BLOCK.sub(" コード ", text)
    text = _INLINE_CODE.sub(r"\1", text)
    text = _LINK.sub(r"\1", text)
    text = _HEADING.sub("", text)
    text = _BOLD_ITALIC.sub(lambda m: m.group(1) or m.group(2), text)
    text = _HORIZONTAL_RULE.sub("", text)
    text = _HTML_TAG.sub("", text)
    text = _DASH.sub(" ", text)
    text = _EMOJI.sub("", text)
    text = _EXCESS_BLANK.sub("\n\n", text)
    return text.strip()


def romanize_english(text: str) -> str:
    """Split camelCase/PascalCase and clean code-style punctuation for TTS."""
    text = _CAMEL.sub(r"\1 \2", text)
    text = _SNAKE_KEBAB.sub(" ", text)
    text = re.sub(r"[(){}\[\]<>;=+*|&^%$#@!~\\]", " ", text)
    text = re.sub(r"\s{2,}", " ", text)
    return text


def split_chunks(text: str, max_len: int) -> list[str]:
    sentences = _SENT_SPLIT.split(text)
    if len(sentences) == 1:
        sentences = _SENT_SPLIT_FALLBACK.split(text)

    chunks: list[str] = []
    buf = ""
    for sent in sentences:
        sent = sent.strip()
        if not sent:
            continue
        if len(sent) > max_len:
            # Hard-split overlong sentence
            for i in range(0, len(sent), max_len):
                chunks.append(sent[i : i + max_len])
            buf = ""
            continue
        if buf and len(buf) + len(sent) + 1 > max_len:
            chunks.append(buf)
            buf = sent
        else:
            buf = f"{buf} {sent}".strip() if buf else sent

    if buf:
        chunks.append(buf)
    return chunks
