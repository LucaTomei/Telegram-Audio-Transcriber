import logging
from aiogram import Bot, Dispatcher, F, Router
from aiogram.filters import Command, CommandObject
from aiogram.types import CallbackQuery, Message
from sqlalchemy import func, select
from .admin import AdminError, create_or_enable_user, list_users, require_admin, set_active, set_admin, set_daily_files, set_daily_minutes
from .config import Settings
from .db import session_scope
from .models import UsageLog
from .processor import AudioJob, JobProcessor
from .repositories import get_user, upsert_seen_user, usage_today

logger = logging.getLogger(__name__)
router = Router()
processor: JobProcessor | None = None
settings_ref: Settings | None = None


def configure(settings: Settings, job_processor: JobProcessor) -> Dispatcher:
    global processor, settings_ref
    processor = job_processor
    settings_ref = settings
    dp = Dispatcher()
    dp.include_router(router)
    return dp


async def _current_user(message: Message):
    async with session_scope() as session:
        user = await upsert_seen_user(session, message.from_user, (
            settings_ref.default_daily_audio_minutes,
            settings_ref.default_daily_files_limit,
        ))
        return user


async def _authorized(message: Message) -> bool:
    user = await _current_user(message)
    if user.is_active:
        return True
    await message.answer(
        "Accesso non autorizzato.\n\n"
        f"Il tuo Telegram user ID è: {message.from_user.id}\n\n"
        "Comunica questo ID all'amministratore per richiedere l'abilitazione."
    )
    return False


@router.message(Command("start"))
async def start(message: Message) -> None:
    if await _authorized(message):
        await message.answer("Bot attivo. Invia un vocale o un file audio.")


@router.message(Command("help"))
async def help_cmd(message: Message) -> None:
    if not await _authorized(message):
        return
    await message.answer("/id\n/status\n/privacy\n/settings\n/ai_on\n/ai_off\n/language it|en|auto")


@router.message(Command("id"))
async def id_cmd(message: Message) -> None:
    await message.answer(f"Il tuo Telegram user ID è: {message.from_user.id}")


@router.message(Command("privacy"))
async def privacy(message: Message) -> None:
    if await _authorized(message):
        await message.answer("I file audio vengono elaborati in directory temporanee e cancellati subito dopo. Testi e audio non vengono salvati.")


@router.message(Command("settings"))
async def user_settings(message: Message) -> None:
    if not await _authorized(message):
        return
    async with session_scope() as session:
        user = await get_user(session, message.from_user.id)
        await message.answer(
            f"Lingua: {user.preferred_language}\n"
            f"Revisione AI: {'sì' if user.ai_enabled else 'no'}\n"
            f"Limite minuti: {user.daily_audio_minutes_limit}\n"
            f"Limite file: {user.daily_files_limit}"
        )


@router.message(Command("status"))
async def status(message: Message) -> None:
    if not await _authorized(message):
        return
    async with session_scope() as session:
        user = await get_user(session, message.from_user.id)
        files, seconds = await usage_today(session, message.from_user.id)
        await message.answer(
            f"File oggi: {files}/{user.daily_files_limit}\n"
            f"Minuti oggi: {round(seconds / 60, 1)}/{user.daily_audio_minutes_limit}"
        )


@router.message(Command("ai_on"))
async def ai_on(message: Message) -> None:
    if not await _authorized(message):
        return
    async with session_scope() as session:
        user = await get_user(session, message.from_user.id)
        user.ai_enabled = True
    await message.answer("Revisione AI attiva.")


@router.message(Command("ai_off"))
async def ai_off(message: Message) -> None:
    if not await _authorized(message):
        return
    async with session_scope() as session:
        user = await get_user(session, message.from_user.id)
        user.ai_enabled = False
    await message.answer("Revisione AI disattiva.")


@router.message(Command("language"))
async def language(message: Message, command: CommandObject) -> None:
    if not await _authorized(message):
        return
    lang = (command.args or "").strip().lower()
    if lang not in {"it", "en", "auto"}:
        await message.answer("Uso: /language it, /language en oppure /language auto")
        return
    async with session_scope() as session:
        user = await get_user(session, message.from_user.id)
        user.preferred_language = lang
    await message.answer(f"Lingua impostata: {lang}")


async def _admin(message: Message):
    async with session_scope() as session:
        return await require_admin(session, message.from_user.id)


def _require_user_id(command: CommandObject, usage: str) -> int:
    parts = (command.args or "").split()
    if not parts:
        raise AdminError(usage)
    try:
        return int(parts[0])
    except ValueError:
        raise AdminError(usage)


def _require_id_value(command: CommandObject, usage: str) -> tuple[int, int]:
    parts = (command.args or "").split()
    if len(parts) < 2:
        raise AdminError(usage)
    try:
        return int(parts[0]), int(parts[1])
    except ValueError:
        raise AdminError(usage)


@router.message(Command("abilita"))
async def abilita(message: Message, command: CommandObject) -> None:
    await _admin(message)
    parts = (command.args or "").split(maxsplit=1)
    usage = "Uso: /abilita TELEGRAM_USER_ID Nome"
    if not parts:
        await message.answer(usage)
        return
    try:
        uid = int(parts[0])
    except ValueError:
        await message.answer(usage)
        return
    name = parts[1] if len(parts) > 1 else parts[0]
    async with session_scope() as session:
        await create_or_enable_user(session, uid, name, settings_ref.default_daily_audio_minutes, settings_ref.default_daily_files_limit)
    await message.answer("Utente abilitato.")


@router.message(Command("disabilita"))
async def disabilita(message: Message, command: CommandObject) -> None:
    await _admin(message)
    uid = _require_user_id(command, "Uso: /disabilita TELEGRAM_USER_ID")
    async with session_scope() as session:
        await set_active(session, uid, False)
    await message.answer("Utente disabilitato.")


@router.message(Command("riabilita"))
async def riabilita(message: Message, command: CommandObject) -> None:
    await _admin(message)
    uid = _require_user_id(command, "Uso: /riabilita TELEGRAM_USER_ID")
    async with session_scope() as session:
        await set_active(session, uid, True)
    await message.answer("Utente riabilitato.")


@router.message(Command("utenti"))
async def utenti(message: Message) -> None:
    await _admin(message)
    async with session_scope() as session:
        rows = await list_users(session)
        text = "\n".join(f"{u.telegram_user_id} {u.display_name or ''} active={u.is_active} admin={u.is_admin}" for u in rows) or "Nessun utente"
    await message.answer(text[:3900])


@router.message(Command("utente"))
async def utente(message: Message, command: CommandObject) -> None:
    await _admin(message)
    uid = _require_user_id(command, "Uso: /utente TELEGRAM_USER_ID")
    async with session_scope() as session:
        user = await get_user(session, uid)
        if not user:
            await message.answer("Utente non trovato")
            return
        await message.answer(
            f"{user.telegram_user_id}\n{user.display_name}\nactive={user.is_active}\nadmin={user.is_admin}\n"
            f"lingua={user.preferred_language}\nminuti={user.daily_audio_minutes_limit}\nfile={user.daily_files_limit}"
        )


@router.message(Command("limite_minuti"))
async def limite_minuti(message: Message, command: CommandObject) -> None:
    await _admin(message)
    uid, value = _require_id_value(command, "Uso: /limite_minuti TELEGRAM_USER_ID NUMERO")
    async with session_scope() as session:
        await set_daily_minutes(session, uid, value)
    await message.answer("Limite minuti aggiornato.")


@router.message(Command("limite_file"))
async def limite_file(message: Message, command: CommandObject) -> None:
    await _admin(message)
    uid, value = _require_id_value(command, "Uso: /limite_file TELEGRAM_USER_ID NUMERO")
    async with session_scope() as session:
        await set_daily_files(session, uid, value)
    await message.answer("Limite file aggiornato.")


@router.message(Command("promuovi_admin"))
async def promuovi_admin(message: Message, command: CommandObject) -> None:
    await _admin(message)
    uid = _require_user_id(command, "Uso: /promuovi_admin TELEGRAM_USER_ID")
    async with session_scope() as session:
        await set_admin(session, uid, True)
    await message.answer("Utente promosso admin.")


@router.message(Command("rimuovi_admin"))
async def rimuovi_admin(message: Message, command: CommandObject) -> None:
    await _admin(message)
    uid = _require_user_id(command, "Uso: /rimuovi_admin TELEGRAM_USER_ID")
    async with session_scope() as session:
        await set_admin(session, uid, False)
    await message.answer("Admin rimosso.")


@router.message(Command("statistiche"))
async def statistiche(message: Message) -> None:
    await _admin(message)
    async with session_scope() as session:
        total = await session.scalar(select(func.count()).select_from(UsageLog))
        ok = await session.scalar(select(func.count()).select_from(UsageLog).where(UsageLog.status == "success"))
    await message.answer(f"Elaborazioni totali: {total or 0}\nCompletate: {ok or 0}")


@router.errors()
async def errors(event) -> None:
    exc = event.exception
    if isinstance(exc, (AdminError, ValueError)):
        await event.update.message.answer(str(exc))
    else:
        logger.exception("Errore handler", exc_info=exc)


@router.message(F.voice | F.audio | F.document | F.video)
async def handle_audio(message: Message) -> None:
    if not await _authorized(message):
        return
    media = message.voice or message.audio or message.document or message.video
    if not media:
        return
    file_name = getattr(media, "file_name", None) or "telegram_voice.oga"
    mime_type = getattr(media, "mime_type", None)
    file_size = getattr(media, "file_size", None)
    status_message = await message.answer("🎧 Audio ricevuto.")
    allow_reply_generation = bool(message.audio or message.document) and not bool(message.voice)
    await processor.submit(AudioJob(message, status_message, media.file_id, file_name, mime_type, file_size, allow_reply_generation))


@router.callback_query(F.data.startswith("reply:"))
async def generate_reply_callback(callback: CallbackQuery) -> None:
    if processor is None or callback.from_user is None or callback.data is None:
        await callback.answer("Richiesta non valida.", show_alert=True)
        return
    token = callback.data.split(":", 1)[1]
    await callback.answer("Genero la risposta...")
    reply = await processor.generate_reply(token, callback.from_user.id)
    if callback.message is None:
        return
    if not reply:
        await callback.message.answer("Non riesco a generare una risposta per questa trascrizione.")
        return
    await callback.message.answer(f"Risposta pronta da copiare:\n\n{reply}")


async def run_bot(bot: Bot, dp: Dispatcher) -> None:
    await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
