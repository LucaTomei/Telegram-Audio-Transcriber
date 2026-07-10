# Telegram Audio Transcriber

Self-hosted Telegram bot for transcribing voice messages and audio files with local Faster-Whisper.

Production deploys use the Docker image published by GitHub Actions:

```text
ghcr.io/lucatomei/telegram-audio-transcriber:latest
```

The production Compose file never builds locally.

## Quick Deploy

Deploy without CLIProxyAPI integration:

```bash
git clone https://github.com/LucaTomei/Telegram-Audio-Transcriber.git \
  /opt/docker/stacks/telegram-audio-transcriber

cd /opt/docker/stacks/telegram-audio-transcriber

cp .env.example .env
nano .env

./scripts/install.sh
```

Deploy with CLIProxyAPI:

```bash
./scripts/install.sh --with-ai
```

Inspect the service:

```bash
docker compose ps
docker compose logs -f --tail=200
```

Update later:

```bash
./scripts/update.sh
```

or, with CLIProxyAPI:

```bash
./scripts/update.sh --with-ai
```

## Required Configuration

Edit `.env` on the server:

```env
TELEGRAM_BOT_TOKEN=
TELEGRAM_ADMIN_USER_ID=

AI_ENABLED=true
AI_BASE_URL=http://cli-proxy-api:8317
AI_API_KEY=
AI_MODEL=claude-sonnet-4-5-20250929
CLI_PROXY_DOCKER_NETWORK=cli-proxy-api_default
```

For a deployment without text cleanup, set:

```env
AI_ENABLED=false
AI_API_KEY=
```

When `AI_ENABLED=true`, `AI_API_KEY` must be set. `AI_BASE_URL` can point to any OpenAI-compatible endpoint. If `/v1` is missing, the app appends it automatically.

Find the Docker network used by `cli-proxy-api`:

```bash
docker inspect cli-proxy-api \
  --format '{{range $name, $_ := .NetworkSettings.Networks}}{{$name}}{{"\n"}}{{end}}'
```

Then set:

```env
CLI_PROXY_DOCKER_NETWORK=<network-name>
```

## What Runs

```mermaid
flowchart LR
    U[Telegram user] --> T[Telegram Bot API]
    T --> B[telegram-audio-transcriber<br/>aiogram long polling]
    B --> Q[asyncio queue]
    Q --> P[worker]
    P --> FP[ffprobe validation]
    P --> FF[ffmpeg normalization]
    P --> W[Faster-Whisper local model]
    P --> A[optional OpenAI-compatible cleanup]
    B --> D[(SQLite in Docker volume)]
    W --> B
    A --> B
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
    Bot->>Bot: Check whitelist and limits
    Bot->>Worker: Queue job
    Worker->>Probe: Detect audio stream
    Probe-->>Worker: Codec, duration, channels
    Worker->>Ffmpeg: Convert to 16 kHz mono WAV
    Worker->>Whisper: Local transcription
    opt AI_ENABLED=true
        Worker->>AI: Send transcript text only
        AI-->>Worker: Corrected transcript
    end
    Worker->>Bot: Send result
    Worker->>Worker: Delete temporary files
```

## Docker Compose Files

Production:

```bash
docker compose up -d
```

Uses:

```text
docker-compose.yml
```

Production with CLIProxyAPI network:

```bash
docker compose -f docker-compose.yml -f docker-compose.ai.yml up -d
```

Local development with build:

```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml up --build
```

## Persistence

Named Docker volumes are used, so no manual host `mkdir` or `chown` is required.

```text
telegram_audio_transcriber_data    -> /app/data
telegram_audio_transcriber_models  -> /app/models
```

SQLite lives in:

```text
/app/data/app.db
```

Faster-Whisper models are cached in:

```text
/app/models
```

The model cache survives container recreation and is not downloaded again unless the model changes or the volume is removed.

Back up the SQLite database:

```bash
./scripts/backup.sh
```

Backups are written to:

```text
./backups/
```

## Supported Inputs

The bot accepts Telegram voice messages, forwarded voice messages, Telegram audio documents, and files containing audio tracks.

Supported extensions include:

```text
.opus .ogg .oga .mp3 .m4a .mp4 .aac .wav .flac .webm .mpeg .mpga .3gp
```

Files without an extension are accepted when `ffprobe` detects a valid audio stream.

## Telegram Commands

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

## Whisper Defaults

CPU-safe defaults:

```env
WHISPER_MODEL=small
WHISPER_DEVICE=cpu
WHISPER_COMPUTE_TYPE=int8
WHISPER_LANGUAGE=it
MAX_CONCURRENT_TRANSCRIPTIONS=1
```

To use a larger model, first check available RAM and CPU, then change:

```env
WHISPER_MODEL=medium
```

or:

```env
WHISPER_MODEL=large-v3
```

## Healthcheck

The healthcheck verifies:

- writable temp directory;
- writable model directory;
- `ffmpeg`;
- `ffprobe`;
- SQLite write support.

It does not load or download the Whisper model, so the container can remain in `starting` while the app initializes and become `healthy` once the runtime is ready.

## GitHub Actions

The pipeline runs tests and Compose validation before publishing.

Published tags:

```text
ghcr.io/lucatomei/telegram-audio-transcriber:latest
ghcr.io/lucatomei/telegram-audio-transcriber:sha-<git-sha>
ghcr.io/lucatomei/telegram-audio-transcriber:<git-tag>
```

The image currently targets:

```text
linux/amd64
```

ARM64 is not published yet because Faster-Whisper native dependencies are more predictable on AMD64 for this deployment target.

## Security Notes

- `.env` is ignored by Git
- no audio files are persisted
- no transcripts are stored
- temporary files are deleted after processing
- `ffmpeg` and `ffprobe` run without `shell=True`
- the container runs as UID/GID `10001`
- no public ports are published
- Docker log rotation is configured in Compose
