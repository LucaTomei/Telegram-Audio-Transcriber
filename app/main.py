import asyncio
import logging
import signal
from pathlib import Path
from aiogram import Bot
from .bot import configure, run_bot
from .ai_client import AIClient
from .commands import setup_bot_commands
from .config import get_settings
from .db import create_schema, init_engine, session_scope
from .logging_config import configure_logging
from .processor import JobProcessor
from .repositories import ensure_admin
from .whisper_service import WhisperService


async def main() -> None:
    settings = get_settings()
    configure_logging(settings.log_level)
    logger = logging.getLogger(__name__)
    ready_file = Path("/app/data/app.ready")
    ready_file.unlink(missing_ok=True)
    if not settings.telegram_bot_token:
        raise RuntimeError("TELEGRAM_BOT_TOKEN mancante")
    if not settings.telegram_admin_user_id:
        raise RuntimeError("TELEGRAM_ADMIN_USER_ID mancante")
    init_engine(settings)
    await create_schema()
    async with session_scope() as session:
        await ensure_admin(
            session,
            settings.telegram_admin_user_id,
            settings.default_daily_audio_minutes,
            settings.default_daily_files_limit,
        )
    logger.info("Caricamento modello Whisper: %s", settings.whisper_model)
    whisper = WhisperService(settings)
    bot = Bot(settings.telegram_bot_token)
    processor = JobProcessor(bot, settings, whisper, AIClient(settings))
    processor.start()
    ready_file.write_text("ready", encoding="utf-8")
    await setup_bot_commands(bot, settings.telegram_admin_user_id)
    dp = configure(settings, processor)
    stop = asyncio.Event()
    for sig in (signal.SIGTERM, signal.SIGINT):
        asyncio.get_running_loop().add_signal_handler(sig, stop.set)
    polling = asyncio.create_task(run_bot(bot, dp))
    waiter = asyncio.create_task(stop.wait())
    done, pending = await asyncio.wait({polling, waiter}, return_when=asyncio.FIRST_COMPLETED)
    for task in pending:
        task.cancel()
    await asyncio.gather(*pending, return_exceptions=True)
    await processor.stop()
    await bot.session.close()
    for task in done:
        task.result()


if __name__ == "__main__":
    asyncio.run(main())
