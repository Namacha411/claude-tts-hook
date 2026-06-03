# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

`claude-tts-hook` is a Claude Code `MessageDisplay` hook that reads assistant messages aloud via a local TTS engine. When invoked without a TTY (by Claude Code's hook system), it reads JSON from stdin and speaks the assistant text. When invoked with a TTY or CLI args, it runs as a management CLI.

## Development Commands

```sh
# Install dependencies into the managed .venv
uv sync

# Run the CLI directly
uv run claude-tts-hook --help

# Run without installing (as end users would)
uvx claude-tts-hook --help
```

No test suite or linter is configured yet. Build with `uv build`.

## Architecture

### Entry Point Dispatch (`src/claude_tts_hook/__init__.py`)

`main()` checks `sys.stdin.isatty()` and `sys.argv` to decide between two modes:
- **Hook mode** (`_run_hook()` in `hook.py`): reads a JSON payload from stdin sent by Claude Code
- **CLI mode** (`_run_cli()` in `cli.py`): argparse subcommands for setup/management

### Hook Mode (`hook.py`)

Handles two payload formats from Claude Code's `MessageDisplay` event:
1. **Streaming delta format**: `{"delta": "...", "message_id": "...", "final": true/false}` — accumulates text in `~/.cache/claude-tts-hook/<message_id>.tmp`, then speaks when `final=true`
2. **Legacy role/content format**: `{"role": "assistant", "content": [...]}` — speaks immediately

After extracting text, it calls `backend.speak(text)`. Debug logs go to `~/.cache/claude-tts-hook/debug.log` when `cfg.debug=true`.

### Text Processing (`text.py`, `katakana.py`)

Before speaking, text is cleaned with `clean_text()` (strips Markdown, code blocks, emoji) and split into chunks via `split_chunks()` that respect sentence boundaries and `max_text_len`. The `romanize_english()` helper splits camelCase/snake_case identifiers into words for natural TTS pronunciation.

### Backend Protocol (`backends/`)

`backends/base.py` defines the `TTSBackend` Protocol with `speak(text)` and `list_voices()`. The factory `get_backend(cfg)` in `backends/__init__.py` returns either `VoisonaBackend` or `VoicevoxBackend`.

| Backend | Port | Auth | Synthesis flow |
|---|---|---|---|
| Voisona Talk | 32766 | Basic auth (`user:password`) | POST → UUID polling |
| VoiceVox | 50021 | None | POST `/audio_query` + POST `/synthesis` (sync) |

### Config (`config.py`)

`Config` is a dataclass loaded from/saved to JSON at:
- Linux/Mac: `~/.config/claude-tts-hook/config.json` (XDG-aware)
- Windows fallback: `%APPDATA%/claude-tts-hook/config.json`

Key fields: `backend`, `language`, `voice_name`, `voice_version`, `speaker_id` (VoiceVox int), `auth`, `max_text_len`, `poll_interval`, `poll_timeout`, `debug`.

### Adding a New Backend

1. Create `src/claude_tts_hook/backends/<name>.py` implementing the `TTSBackend` Protocol
2. Register it in `backends/__init__.py`'s `get_backend()` factory
3. Add any new config fields to `Config` in `config.py`
