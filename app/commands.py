import logging
from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.types import BotCommand, BotCommandScopeAllPrivateChats, BotCommandScopeChat

logger = logging.getLogger(__name__)

LANGUAGE_CODE = "it"

PUBLIC_COMMANDS = [
    BotCommand(command="start", description="Avvia il bot e mostra le istruzioni"),
    BotCommand(command="help", description="Mostra la guida e i formati supportati"),
    BotCommand(command="id", description="Mostra il tuo Telegram User ID"),
    BotCommand(command="status", description="Mostra autorizzazione, utilizzo e limiti"),
    BotCommand(command="settings", description="Mostra lingua e revisione AI configurate"),
    BotCommand(command="language", description="Imposta la lingua: it, en oppure auto"),
    BotCommand(command="ai_on", description="Abilita la revisione AI delle trascrizioni"),
    BotCommand(command="ai_off", description="Disabilita la revisione AI"),
    BotCommand(command="privacy", description="Mostra come vengono trattati audio e dati"),
]

ADMIN_COMMANDS = [
    BotCommand(command="abilita", description="Abilita un utente"),
    BotCommand(command="disabilita", description="Disabilita un utente"),
    BotCommand(command="riabilita", description="Riabilita un utente"),
    BotCommand(command="utenti", description="Elenca tutti gli utenti"),
    BotCommand(command="utente", description="Mostra i dettagli di un utente"),
    BotCommand(command="limite_minuti", description="Imposta il limite giornaliero di minuti"),
    BotCommand(command="limite_file", description="Imposta il limite giornaliero di file"),
    BotCommand(command="promuovi_admin", description="Promuove un utente ad amministratore"),
    BotCommand(command="rimuovi_admin", description="Rimuove i privilegi di amministratore"),
    BotCommand(command="statistiche", description="Mostra le statistiche di utilizzo"),
]


async def setup_bot_commands(bot: Bot, admin_user_id: int) -> None:
    """Registra i menu comandi Telegram durante lo startup.

    I comandi pubblici sono visibili in tutte le chat private; i comandi admin
    vengono aggiunti soltanto alla chat privata dell'amministratore. La chiamata
    non deve impedire l'avvio del bot: eventuali errori temporanei di Telegram
    vengono registrati nei log (senza esporre il token) e ignorati.
    """
    try:
        # Rimuove il menu di default precedente per evitare comandi obsoleti o duplicati.
        await bot.delete_my_commands(language_code=LANGUAGE_CODE)
        await bot.set_my_commands(
            PUBLIC_COMMANDS,
            scope=BotCommandScopeAllPrivateChats(),
            language_code=LANGUAGE_CODE,
        )
        if admin_user_id:
            await bot.set_my_commands(
                PUBLIC_COMMANDS + ADMIN_COMMANDS,
                scope=BotCommandScopeChat(chat_id=admin_user_id),
                language_code=LANGUAGE_CODE,
            )
        logger.info(
            "Menu comandi Telegram configurato (%d pubblici, %d admin)",
            len(PUBLIC_COMMANDS),
            len(ADMIN_COMMANDS),
        )
    except TelegramAPIError as exc:
        logger.warning("Impossibile configurare i comandi Telegram: %s", exc)
