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
| [VoiceVox](https://voicevox.hiroshiba.jp/) | Win / Mac / Linux | ✓ | REST API on `localhost:50021` |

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

This creates `~/.config/claude-tts-hook/config.json`. Edit it to set your backend and credentials:

```json
{
  "backend": "voisona",
  "language": "ja_JP",
  "voice_name": null,
  "voice_version": null,
  "auth": "username:password",
  "max_text_len": 500,
  "poll_interval": 0.5,
  "poll_timeout": 60.0
}
```

### 2. Pick a voice

```sh
uvx claude-tts-hook pick
```

### 3. Register as a Claude Code hook

Add to `~/.claude/settings.json`:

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
claude-tts-hook init          # create default config
claude-tts-hook show          # show config (password masked)
claude-tts-hook set KEY VALUE # update a config value
claude-tts-hook voices        # list voices from the API
claude-tts-hook pick          # interactive voice picker
```

## License

MIT
