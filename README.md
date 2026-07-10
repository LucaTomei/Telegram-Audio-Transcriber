<div align="center">

# 🎙️ Telegram Audio Transcriber

Self-hosted Telegram bot for transcribing voice messages, WhatsApp OPUS files and audio with Faster-Whisper and optional AI cleanup.

**Send audio. Receive text. Everything else happens automatically.**

[![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Docker](https://img.shields.io/badge/Docker-ready-2496ED?logo=docker&logoColor=white)](https://www.docker.com/)
[![Telegram Bot](https://img.shields.io/badge/Telegram-Bot-26A5E4?logo=telegram&logoColor=white)](https://core.telegram.org/bots)
[![Faster Whisper](https://img.shields.io/badge/Faster--Whisper-local-16A34A)](https://github.com/SYSTRAN/faster-whisper)
[![GHCR](https://img.shields.io/badge/GHCR-image-0F172A?logo=github&logoColor=white)](https://github.com/LucaTomei/Telegram-Audio-Transcriber/pkgs/container/telegram-audio-transcriber)
[![Build and Push Docker Image](https://github.com/LucaTomei/Telegram-Audio-Transcriber/actions/workflows/docker-image.yml/badge.svg)](https://github.com/LucaTomei/Telegram-Audio-Transcriber/actions/workflows/docker-image.yml)
[![License](https://img.shields.io/github/license/LucaTomei/Telegram-Audio-Transcriber)](https://github.com/LucaTomei/Telegram-Audio-Transcriber)
[![amd64](https://img.shields.io/badge/linux-amd64-blue)](https://github.com/LucaTomei/Telegram-Audio-Transcriber/pkgs/container/telegram-audio-transcriber)

</div>

## Overview

Telegram Audio Transcriber receives Telegram voice messages, forwarded voice notes and audio documents, validates them with `ffprobe`, normalizes them with `ffmpeg`, transcribes them locally with Faster-Whisper, optionally cleans up the text through an OpenAI-compatible endpoint, and sends the final transcript back to Telegram.

It is designed for a private self-hosted setup: no public ports, no Telegram webhooks, no cloud speech-to-text, controlled access through an admin-managed whitelist, and persistent Docker volumes for SQLite and Whisper model cache.

## Demo

![Telegram Audio Transcriber demo](docs/screenshots/telegram-demo.svg)

Typical output:

```text
📝 Transcription

Final transcribed text...

Language: it · Duration: 02:34 · Model: small · AI cleanup: yes
```

## Features

- Local transcription with Faster-Whisper
- Telegram long polling, no public ports required
- Voice messages, forwarded audio, WhatsApp OPUS and common audio containers
- Content inspection with `ffprobe`, not just extension checks
- Automatic conversion to 16 kHz mono WAV with `ffmpeg`
- Optional AI cleanup through any OpenAI-compatible API
- Inline "generate reply" action for audio files, ready to copy and paste
- User whitelist, admin roles and daily limits
- SQLite metadata storage with SQLAlchemy 2
- No audio or transcript persistence
- Docker Compose production deploy from GHCR
- Named Docker volumes for database and model cache
- Fast GitHub Actions pipeline with GHCR publishing

## Quick Start

Deploy without AI cleanup:

```bash
git clone https://github.com/LucaTomei/Telegram-Audio-Transcriber.git \
  /opt/docker/stacks/telegram-audio-transcriber

cd /opt/docker/stacks/telegram-audio-transcriber

cp .env.example .env
nano .env

./scripts/install.sh
```

Deploy with CLIProxyAPI or another OpenAI-compatible endpoint:

```bash
./scripts/install.sh --with-ai
```

Inspect the service:

```bash
docker compose ps
docker compose logs -f --tail=200
```

Production uses the published image:

```text
ghcr.io/lucatomei/telegram-audio-transcriber:latest
```

The production Compose file does not build locally. Development builds are isolated in `docker-compose.dev.yml`:

```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml up --build
```

## How It Works

```mermaid
flowchart LR
    U[Telegram user] --> T[Telegram Bot API]
    T --> B[Bot container<br/>aiogram long polling]
    B --> Auth[Whitelist and limits]
    Auth --> Q[asyncio queue]
    Q --> P[Worker]
    P --> Probe[ffprobe<br/>validate audio]
    P --> Convert[ffmpeg<br/>normalize WAV]
    P --> Whisper[Faster-Whisper<br/>local model]
    P --> AI[Optional AI cleanup]
    B --> DB[(SQLite<br/>users and usage)]
    B --> M[(Whisper model cache)]
    Whisper --> B
    AI --> B
    B --> T
    T --> U
```

```mermaid
sequenceDiagram
    participant User
    participant Bot
    participant Worker
    participant Probe as ffprobe
    participant Ffmpeg as ffmpeg
    participant Whisper
    participant AI

    User->>Bot: Send voice or audio file
    Bot->>Bot: Check user whitelist and daily limits
    Bot->>Worker: Queue transcription job
    Worker->>Probe: Detect codec, duration and audio streams
    Probe-->>Worker: Valid audio metadata
    Worker->>Ffmpeg: Convert to 16 kHz mono WAV
    Worker->>Whisper: Transcribe locally
    opt AI_ENABLED=true
        Worker->>AI: Send transcript text only
        AI-->>Worker: Cleaned transcript
    end
    Worker->>Bot: Send transcript and optional reply button
    Worker->>Worker: Delete temporary files
```

## Supported Formats

The bot accepts Telegram voice messages, forwarded voice messages, audio attachments, video containers with audio tracks and Telegram documents containing audio.

Supported extensions:

```text
.opus .ogg .oga .mp3 .m4a .mp4 .aac .wav .flac .webm .mpeg .mpga .3gp
```

Files without an extension are accepted when `ffprobe` detects a valid audio stream. Misleading extensions are handled by inspecting the actual media content.

WhatsApp OPUS files are supported, including OGG containers with OPUS audio and files with generic MIME types.

## AI Configuration

AI cleanup is optional. The transcription itself always happens locally with Faster-Whisper.

When AI is enabled, audio files receive an inline action after transcription that can generate a short reply ready to copy and paste. Telegram voice messages do not show this action.

Minimal AI configuration:

```env
AI_ENABLED=true
AI_BASE_URL=http://cli-proxy-api:8317
AI_API_KEY=
AI_MODEL=claude-sonnet-4-5-20250929
AI_TIMEOUT_SECONDS=120
CLI_PROXY_DOCKER_NETWORK=cli-proxy-api_default
```

Disable AI cleanup:

```env
AI_ENABLED=false
AI_API_KEY=
```

`AI_BASE_URL` can point to any OpenAI-compatible endpoint. If `/v1` is not present, the app appends it automatically.

Find the Docker network used by `cli-proxy-api`:

```bash
docker inspect cli-proxy-api \
  --format '{{range $name, $_ := .NetworkSettings.Networks}}{{$name}}{{"\n"}}{{end}}'
```

Deploy with the AI network override:

```bash
./scripts/install.sh --with-ai
```

## User Management And Commands

Only the configured admin and explicitly enabled users can use the bot. On first startup, `TELEGRAM_ADMIN_USER_ID` is created as an active admin.

The Telegram command menu is configured automatically at startup: user commands are registered for all private chats, while admin commands are added only to the admin's private chat (identified by `TELEGRAM_ADMIN_USER_ID`). Any previous menu is refreshed so no stale or duplicate entries remain. If Telegram returns a temporary error during registration the bot still starts and the failure is only logged.

User commands:

```text
/start
/help
/id
/status
/privacy
/settings
/ai_on
/ai_off
/language it
/language en
/language auto
```

Admin commands:

```text
/abilita TELEGRAM_USER_ID Name
/disabilita TELEGRAM_USER_ID
/riabilita TELEGRAM_USER_ID
/utenti
/utente TELEGRAM_USER_ID
/limite_minuti TELEGRAM_USER_ID NUMBER
/limite_file TELEGRAM_USER_ID NUMBER
/promuovi_admin TELEGRAM_USER_ID
/rimuovi_admin TELEGRAM_USER_ID
/statistiche
```

The last active admin cannot be disabled or demoted.

## Recommended Resources

CPU-safe defaults:

```env
WHISPER_MODEL=small
WHISPER_DEVICE=cpu
WHISPER_COMPUTE_TYPE=int8
WHISPER_LANGUAGE=it
MAX_CONCURRENT_TRANSCRIPTIONS=1
```

Recommended starting point:

| Resource | Recommendation |
| --- | --- |
| CPU | 2+ cores |
| RAM | 3 GB minimum for `small`, more for larger models |
| Disk | 5+ GB free for image, SQLite and model cache |
| Architecture | `linux/amd64` |

To use a larger model, first check available RAM and CPU, then change:

```env
WHISPER_MODEL=medium
```

or:

```env
WHISPER_MODEL=large-v3
```

The model cache is stored in the named volume `telegram_audio_transcriber_models` and survives container recreation.

## Privacy And Security

- Audio files are temporary and deleted after processing
- Transcripts are not stored in SQLite
- Text sent to the optional AI endpoint is not logged
- Reply generation keeps the transcript in memory only for a short time
- Only metadata and usage counters are persisted
- Access is whitelist-based
- Daily file and audio-minute limits are enforced
- `ffmpeg` and `ffprobe` are executed without `shell=True`
- The container runs as UID/GID `10001`
- No public ports are published
- `.env` is ignored by Git
- Docker log rotation is configured in Compose

Persistent volumes:

```text
telegram_audio_transcriber_data    -> /app/data
telegram_audio_transcriber_models  -> /app/models
```

## Updates And Backups

Back up the SQLite database:

```bash
./scripts/backup.sh
```

Update without AI:

```bash
./scripts/update.sh
```

Update with AI:

```bash
./scripts/update.sh --with-ai
```

Manual status checks:

```bash
docker compose ps
docker compose logs --tail=200 telegram-audio-transcriber
docker inspect --format='{{json .State.Health}}' telegram-audio-transcriber
docker port telegram-audio-transcriber
```

`docker port telegram-audio-transcriber` should return no published ports.

## Troubleshooting

Check container logs:

```bash
docker compose logs -f --tail=200 telegram-audio-transcriber
```

Validate Compose:

```bash
docker compose config
docker compose -f docker-compose.yml -f docker-compose.ai.yml config
```

Check AI connectivity:

```bash
docker compose exec telegram-audio-transcriber python -m app.check_ai
```

Check the CLIProxyAPI network:

```bash
docker inspect cli-proxy-api \
  --format '{{range $name, $_ := .NetworkSettings.Networks}}{{$name}}{{"\n"}}{{end}}'
```

Common issues:

| Symptom | Fix |
| --- | --- |
| Bot exits immediately | Check `TELEGRAM_BOT_TOKEN` and `TELEGRAM_ADMIN_USER_ID` |
| AI cleanup fails | Check `AI_API_KEY`, `AI_BASE_URL` and Docker network override |
| Container stays `starting` | First model load can take time; check logs |
| Audio rejected | Verify duration, size and whether `ffprobe` detects an audio track |
| Slow transcription | Keep `MAX_CONCURRENT_TRANSCRIPTIONS=1` on small CPU servers |

## Roadmap

- Optional web dashboard for users and usage
- Per-user default language in admin commands
- Exportable admin reports
- Better progress details for long files
- Optional GPU profile for compatible hosts
- More integration tests around Telegram media variants
