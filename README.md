# Telegram Audio Transcriber

Self-hosted Telegram bot for transcribing voice messages and audio files with local Faster-Whisper.

The bot runs with Telegram long polling, stores only users and usage metadata in SQLite, and deletes downloaded audio files immediately after processing.

## Features

- Telegram voice messages, forwarded voice messages, audio documents, and common audio/video containers
- WhatsApp OPUS files, including files with missing or misleading extensions
- Content validation with `ffprobe`, not just file extensions
- Audio normalization with `ffmpeg`
- Local transcription through Faster-Whisper
- Optional text cleanup through an OpenAI-compatible endpoint
- User whitelist with admin commands
- Daily file and audio-minute limits
- Internal async queue with configurable concurrency
- SQLite persistence for users and usage logs
- No public container ports
- Docker Compose deployment
- GitHub Actions image build and push to GHCR

## Architecture

```mermaid
flowchart LR
    U[Telegram user] --> T[Telegram Bot API]
    T --> B[Bot container<br/>aiogram long polling]
    B --> Q[asyncio queue]
    Q --> P[Audio worker]
    P --> FP[ffprobe<br/>metadata validation]
    P --> FF[ffmpeg<br/>16 kHz mono WAV]
    P --> W[Faster-Whisper<br/>local model]
    P --> A[Optional AI cleanup<br/>OpenAI-compatible API]
    B --> DB[(SQLite<br/>users + usage logs)]
    W --> B
    A --> B
    B --> T
    T --> U
```

## Processing Flow

```mermaid
sequenceDiagram
    participant User
    participant Bot
    participant Queue
    participant Worker
    participant FFprobe
    participant FFmpeg
    participant Whisper
    participant AI

    User->>Bot: Send voice/audio/document
    Bot->>Bot: Check whitelist and limits
    Bot->>Queue: Enqueue job
    Queue->>Worker: Start processing
    Worker->>Bot: Update status: Download
    Worker->>FFprobe: Inspect media streams
    FFprobe-->>Worker: Audio metadata
    Worker->>FFmpeg: Normalize to WAV
    Worker->>Whisper: Transcribe locally
    opt AI cleanup enabled
        Worker->>AI: Send transcript text only
        AI-->>Worker: Corrected text
    end
    Worker->>Bot: Send transcript
    Worker->>Worker: Delete temporary files
```

## Supported Inputs

The bot accepts Telegram voice messages, audio files, video containers with audio tracks, forwarded voice messages, and Telegram documents containing audio.

Supported extensions include:

```text
.opus .ogg .oga .mp3 .m4a .mp4 .aac .wav .flac .webm .mpeg .mpga .3gp
```

Files without an extension are accepted when `ffprobe` detects a valid audio stream.

## Runtime Stack

- Python 3.12
- aiogram 3
- Faster-Whisper
- ffmpeg and ffprobe
- SQLite
- SQLAlchemy 2
- httpx
- Docker and Docker Compose

## Directory Layout

```text
/opt/docker/stacks/telegram-audio-transcriber/
├── app/
├── data/
├── logs/
├── tests/
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── .env
├── .env.example
├── .dockerignore
└── README.md
```

## Environment

Copy the example file and fill the real secrets on the server only:

```bash
cp .env.example .env
chmod 600 .env
```

Minimum required values:

```env
TELEGRAM_BOT_TOKEN=
TELEGRAM_ADMIN_USER_ID=

AI_ENABLED=true
AI_BASE_URL=http://ai-gateway.example:8317
AI_API_KEY=
AI_MODEL=claude-sonnet-4-5-20250929
```

`AI_BASE_URL` can point to any OpenAI-compatible endpoint. The app automatically appends `/v1` when the base URL does not already include it.

## Deployment On infra-core

Run the preflight checks first:

```bash
docker --version
docker compose version
df -h /opt /
uname -a
nproc
free -h
test -e /opt/docker/stacks/telegram-audio-transcriber && echo "directory already exists"
```

Create the stack directory:

```bash
sudo mkdir -p /opt/docker/stacks/telegram-audio-transcriber
sudo rsync -a --exclude .git --exclude .env ./ /opt/docker/stacks/telegram-audio-transcriber/
cd /opt/docker/stacks/telegram-audio-transcriber
cp .env.example .env
chmod 600 .env
mkdir -p data/models data/temp logs
sudo chown -R 10001:10001 data logs
```

Validate, build, test, and start:

```bash
cd /opt/docker/stacks/telegram-audio-transcriber
docker compose config
docker compose build
docker compose run --rm telegram-audio-transcriber pytest
docker compose up -d
```

Verify the running service:

```bash
docker compose ps
docker compose logs --tail=200 telegram-audio-transcriber
docker inspect --format='{{json .State.Health}}' telegram-audio-transcriber
docker port telegram-audio-transcriber
docker compose exec telegram-audio-transcriber python -m app.check_ai
```

`docker port telegram-audio-transcriber` should return no published ports.

## Docker Image

The GitHub Actions workflow builds and pushes the image to GitHub Container Registry on every push to `main`:

```text
ghcr.io/<owner>/telegram-audio-transcriber:latest
```

```mermaid
flowchart LR
    C[Push to main] --> G[GitHub Actions]
    G --> B[Docker build]
    B --> R[GHCR package]
    R --> S[infra-core pull/deploy]
```

## Whisper Model

Recommended initial CPU configuration:

```env
WHISPER_MODEL=small
WHISPER_DEVICE=cpu
WHISPER_COMPUTE_TYPE=int8
WHISPER_LANGUAGE=it
MAX_CONCURRENT_TRANSCRIPTIONS=1
```

The model cache is persisted in:

```text
data/models
```

To move to a larger model, increase available RAM and timeout values first, then update:

```env
WHISPER_MODEL=medium
```

or:

```env
WHISPER_MODEL=large-v3
```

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

## Privacy And Security

- No audio files are persisted
- No transcripts are stored
- Only metadata is written to SQLite
- Temporary directories are unique per job
- Temporary files are removed in `finally` blocks
- User access is whitelist-based
- Daily limits are enforced per user
- `ffprobe` validates media contents
- `ffmpeg` is executed without `shell=True`
- The Docker container runs as a non-root user
- No public ports are exposed
- `.env` is ignored by Git

## Updates

Back up the database before updating:

```bash
cd /opt/docker/stacks/telegram-audio-transcriber
cp data/app.db "data/app.db.backup.$(date +%Y%m%d_%H%M%S)"
docker compose build --pull
docker compose up -d
docker image prune -f
```

## Tests

Run the unit test suite:

```bash
pytest
```

Inside Docker:

```bash
docker compose run --rm telegram-audio-transcriber pytest
```
