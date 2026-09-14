# claude-tts-hook

[Claude Code](https://claude.ai/code) hook that reads assistant messages aloud via a local TTS engine.

## Features

- Plugs into Claude Code's `MessageDisplay` hook — no polling, no transcript parsing needed
- Splits long responses into chunks and speaks them sequentially
- Cleans Markdown before speaking (strips code blocks, headings, links, etc.)
- Converts English words / camelCase identifiers to katakana for natural Japanese TTS
- Multi-backend: drop in your preferred local TTS engine

## Supported backends

| Backend | OS | Free | Notes |
|---|---|---|---|
| [Voisona Talk](https://voisona.com/talk/) | Win / Mac | ✓ | REST API on `localhost:32766` |
| [VoiceVox](https://voicevox.hiroshiba.jp/) | Win / Mac / Linux | ✓ | REST API on `localhost:50021`. **Untested** — implemented against the API docs but not yet verified end-to-end against a running VoiceVox instance. Reports welcome. |

## Installation

```sh
uv tool install claude-tts-hook
```

Or run without installing:

```sh
uvx claude-tts-hook --help
```

## Setup

### 1. Create config

```sh
uvx claude-tts-hook init
```

This creates `~/.config/claude-tts-hook/config.toml` (Windows: `%APPDATA%/claude-tts-hook/config.toml`) with only the selected backend's section. Edit it to set your credentials:

```toml
backend = "voisona"
max_text_len = 500

[voisona]
language = "ja_JP"
auth = "username:password"
poll_interval = 0.5
poll_timeout = 60.0
```

Using VoiceVox instead? Run `uvx claude-tts-hook init voicevox` to generate a `[voicevox]` section instead of `[voisona]`.

### 2. Pick a voice

```sh
uvx claude-tts-hook pick
```

### 3. Register as a Claude Code hook

```sh
uvx claude-tts-hook register
```

Or add manually to `~/.claude/settings.json`:

```json
{
  "hooks": {
    "MessageDisplay": [
      {
        "matcher": "",
        "hooks": [{ "type": "command", "command": "uvx claude-tts-hook" }]
      }
    ]
  }
}
```

## CLI

```sh
claude-tts-hook init [backend] [--force] # create default config (backend: voisona|voicevox, default voisona)
claude-tts-hook show                    # show config (password masked)
claude-tts-hook set KEY VALUE           # update a config value
claude-tts-hook voices                  # list voices from the API
claude-tts-hook pick                    # interactive voice picker
claude-tts-hook register [--command …] # register as Claude Code hook
claude-tts-hook unregister [--command …] # remove hook registration
```

### Setting config values

Top-level keys (`backend`, `max_text_len`, `debug`) are set directly:

```sh
claude-tts-hook set backend voicevox
claude-tts-hook set debug true
```

Backend-specific keys use `backend.field` notation:

```sh
claude-tts-hook set voisona.auth "user:pass"
claude-tts-hook set voicevox.speaker_id 1
```

## License

MIT
