import asyncio
import logging
import secrets
import shutil
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING
from aiogram import Bot
from aiogram.types import FSInputFile, InlineKeyboardButton, InlineKeyboardMarkup, Message
from .audio import AudioError, convert_to_wav, probe_audio
from .ai_client import AIClient
from .config import Settings
from .db import session_scope
from .repositories import add_usage, get_user, usage_today
from .utils import format_duration, is_supported_extension, safe_join, sanitize_filename, split_telegram_text

if TYPE_CHECKING:
    from .whisper_service import WhisperService

logger = logging.getLogger(__name__)


@dataclass
class AudioJob:
    message: Message
    status_message: Message
    file_id: str
    file_name: str | None
    mime_type: str | None
    file_size: int | None
    allow_reply_generation: bool = False


@dataclass
class ReplyContext:
    user_id: int
    text: str
    created_at: float


class JobProcessor:
    def __init__(self, bot: Bot, settings: Settings, whisper: "WhisperService", ai_client: AIClient):
        self.bot = bot
        self.settings = settings
        self.whisper = whisper
        self.ai_client = ai_client
        self.queue: asyncio.Queue[AudioJob] = asyncio.Queue()
        self.semaphore = asyncio.Semaphore(settings.max_concurrent_transcriptions)
        self.tasks: list[asyncio.Task] = []
        self.stopping = asyncio.Event()
        self.reply_contexts: dict[str, ReplyContext] = {}
        self.reply_context_ttl_seconds = 1800

    def start(self) -> None:
        for _ in range(max(1, self.settings.max_concurrent_transcriptions)):
            self.tasks.append(asyncio.create_task(self._worker()))

    async def stop(self) -> None:
        self.stopping.set()
        for task in self.tasks:
            task.cancel()
        await asyncio.gather(*self.tasks, return_exceptions=True)

    async def submit(self, job: AudioJob) -> None:
        await self.queue.put(job)

    async def _worker(self) -> None:
        while not self.stopping.is_set():
            job = await self.queue.get()
            try:
                async with self.semaphore:
                    await self._process(job)
            finally:
                self.queue.task_done()

    async def _status(self, job: AudioJob, text: str) -> None:
        try:
            await job.status_message.edit_text(text)
        except Exception:
            logger.debug("Aggiornamento stato non riuscito", exc_info=True)

    async def _process(self, job: AudioJob) -> None:
        started = time.monotonic()
        temp_root = Path(self.settings.temp_dir)
        temp_root.mkdir(parents=True, exist_ok=True)
        workdir = Path(tempfile.mkdtemp(prefix="job-", dir=temp_root))
        user_id = job.message.from_user.id
        status = "error"
        duration = None
        ai_used = False
        language = None
        error_message = None
        try:
            async with session_scope() as session:
                user = await get_user(session, user_id)
                if user is None or not user.is_active:
                    raise PermissionError("Utente non autorizzato")
                files_today, seconds_today = await usage_today(session, user_id)
                if files_today >= user.daily_files_limit:
                    raise ValueError("Limite giornaliero file raggiunto")
                if seconds_today >= user.daily_audio_minutes_limit * 60:
                    raise ValueError("Limite giornaliero minuti raggiunto")

            if job.file_size and job.file_size > self.settings.max_file_size_bytes:
                raise ValueError("File troppo grande")
            if not is_supported_extension(job.file_name):
                raise ValueError("Formato file non supportato")

            await self._status(job, "🎧 Audio ricevuto.\n⬇️ Download...")
            downloaded = safe_join(workdir, sanitize_filename(job.file_name, "audio"))
            tg_file = await self.bot.get_file(job.file_id)
            await self.bot.download_file(tg_file.file_path, destination=downloaded, timeout=self.settings.telegram_download_timeout_seconds)

            await self._status(job, "🎧 Audio ricevuto.\n⬇️ Download...\n🔎 Verifica...")
            info = await probe_audio(downloaded, self.settings.ffprobe_timeout_seconds)
            duration = info.duration_seconds
            if duration > self.settings.max_audio_duration_seconds:
                raise ValueError("Audio troppo lungo")
            async with session_scope() as session:
                user = await get_user(session, user_id)
                files_today, seconds_today = await usage_today(session, user_id)
                if files_today + 1 > user.daily_files_limit or seconds_today + duration > user.daily_audio_minutes_limit * 60:
                    raise ValueError("Limite giornaliero superato")
                language = user.preferred_language

            await self._status(job, "🎧 Audio ricevuto.\n⬇️ Download...\n🔎 Verifica...\n🔄 Conversione...")
            wav_path = workdir / "normalized.wav"
            await convert_to_wav(downloaded, wav_path, self.settings.ffmpeg_timeout_seconds)

            await self._status(job, "🎧 Audio ricevuto.\n⬇️ Download...\n🔎 Verifica...\n🔄 Conversione...\n📝 Trascrizione...")
            raw_text, detected_language = await asyncio.wait_for(
                self.whisper.transcribe(wav_path, language or self.settings.whisper_language),
                timeout=self.settings.transcription_timeout_seconds,
            )
            language = detected_language
            text = raw_text
            async with session_scope() as session:
                user = await get_user(session, user_id)
                use_ai = bool(user and user.ai_enabled)
            if use_ai:
                await self._status(job, "🎧 Audio ricevuto.\n⬇️ Download...\n🔎 Verifica...\n🔄 Conversione...\n📝 Trascrizione...\n✨ Correzione AI...")
                text, ai_used = await self.ai_client.correct(raw_text)

            await self._status(job, "✅ Completato.")
            reply_token = None
            if job.allow_reply_generation and text.strip() and use_ai and self.settings.ai_enabled and self.settings.ai_api_key:
                reply_token = self.store_reply_context(user_id, text)
            await self._send_result(job.message, text, language, duration, ai_used, reply_token)
            status = "success"
        except (AudioError, ValueError, PermissionError, asyncio.TimeoutError) as exc:
            error_message = str(exc)[:500]
            await job.status_message.edit_text(f"Errore: {error_message}")
        except Exception as exc:
            logger.exception("Elaborazione non riuscita per utente %s", user_id)
            error_message = exc.__class__.__name__
            await job.status_message.edit_text("Errore durante l'elaborazione.")
        finally:
            processing_seconds = time.monotonic() - started
            shutil.rmtree(workdir, ignore_errors=True)
            async with session_scope() as session:
                await add_usage(
                    session,
                    telegram_user_id=user_id,
                    file_name=sanitize_filename(job.file_name, "audio"),
                    mime_type=job.mime_type,
                    file_size_bytes=job.file_size,
                    duration_seconds=duration,
                    status=status,
                    processing_seconds=processing_seconds,
                    whisper_model=self.settings.whisper_model,
                    language=language,
                    ai_used=ai_used,
                    error_message=error_message,
                )

    def _cleanup_reply_contexts(self) -> None:
        now = time.monotonic()
        expired = [
            token for token, context in self.reply_contexts.items()
            if now - context.created_at > self.reply_context_ttl_seconds
        ]
        for token in expired:
            self.reply_contexts.pop(token, None)

    def store_reply_context(self, user_id: int, text: str) -> str:
        self._cleanup_reply_contexts()
        token = secrets.token_urlsafe(12)
        self.reply_contexts[token] = ReplyContext(user_id=user_id, text=text, created_at=time.monotonic())
        return token

    async def generate_reply(self, token: str, user_id: int) -> str | None:
        self._cleanup_reply_contexts()
        context = self.reply_contexts.get(token)
        if context is None or context.user_id != user_id:
            return None
        return await self.ai_client.generate_reply(context.text)

    async def _send_result(self, message: Message, text: str, language: str | None, duration: float | None, ai_used: bool, reply_token: str | None = None) -> None:
        footer = f"\n\nLingua: {language or 'auto'} · Durata: {format_duration(duration)} · Modello: {self.settings.whisper_model} · Revisione AI: {'sì' if ai_used else 'no'}"
        body = f"📝 Trascrizione\n\n{text or '[nessun testo rilevato]'}{footer}"
        chunks = split_telegram_text(body)
        reply_markup = None
        if reply_token:
            reply_markup = InlineKeyboardMarkup(inline_keyboard=[[
                InlineKeyboardButton(text="Genera risposta da copiare", callback_data=f"reply:{reply_token}")
            ]])
        for index, chunk in enumerate(chunks):
            await message.answer(chunk, reply_markup=reply_markup if index == len(chunks) - 1 else None)
        if len(body) > 12000:
            temp_root = Path(self.settings.temp_dir)
            temp_root.mkdir(parents=True, exist_ok=True)
            txt = Path(tempfile.mkdtemp(prefix="txt-", dir=temp_root)) / "trascrizione.txt"
            try:
                txt.write_text(body, encoding="utf-8")
                await message.answer_document(FSInputFile(txt))
            finally:
                shutil.rmtree(txt.parent, ignore_errors=True)
