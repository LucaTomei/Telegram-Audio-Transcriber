import logging
from unittest.mock import AsyncMock
import pytest
from aiogram.exceptions import TelegramAPIError
from aiogram.types import BotCommandScopeAllPrivateChats, BotCommandScopeChat
from app.commands import ADMIN_COMMANDS, PUBLIC_COMMANDS, setup_bot_commands

ADMIN_ID = 4242


def _commands(call):
    return call.args[0] if call.args else call.kwargs["commands"]


@pytest.mark.asyncio
async def test_public_commands_registered_for_all_private_chats():
    bot = AsyncMock()
    await setup_bot_commands(bot, ADMIN_ID)
    call = next(
        c for c in bot.set_my_commands.await_args_list
        if isinstance(c.kwargs["scope"], BotCommandScopeAllPrivateChats)
    )
    assert [c.command for c in _commands(call)] == [c.command for c in PUBLIC_COMMANDS]
    assert not any(cmd.command in {c.command for c in ADMIN_COMMANDS} for cmd in _commands(call))
    assert call.kwargs["language_code"] == "it"


@pytest.mark.asyncio
async def test_admin_commands_registered_only_for_admin_chat():
    bot = AsyncMock()
    await setup_bot_commands(bot, ADMIN_ID)
    call = next(
        c for c in bot.set_my_commands.await_args_list
        if isinstance(c.kwargs["scope"], BotCommandScopeChat)
    )
    assert call.kwargs["scope"].chat_id == ADMIN_ID
    names = {c.command for c in _commands(call)}
    # La chat admin mostra sia i comandi pubblici sia quelli admin.
    assert {c.command for c in ADMIN_COMMANDS} <= names
    assert {c.command for c in PUBLIC_COMMANDS} <= names


@pytest.mark.asyncio
async def test_scopes_and_language_code_are_correct():
    bot = AsyncMock()
    await setup_bot_commands(bot, ADMIN_ID)
    calls = bot.set_my_commands.await_args_list
    assert len(calls) == 2
    assert {type(c.kwargs["scope"]) for c in calls} == {
        BotCommandScopeAllPrivateChats,
        BotCommandScopeChat,
    }
    assert all(c.kwargs["language_code"] == "it" for c in calls)


@pytest.mark.asyncio
async def test_telegram_error_is_not_blocking(caplog):
    bot = AsyncMock()
    bot.set_my_commands.side_effect = TelegramAPIError(method=None, message="rate limited")
    with caplog.at_level(logging.WARNING):
        await setup_bot_commands(bot, ADMIN_ID)  # non deve sollevare
    assert any("comandi Telegram" in r.getMessage() for r in caplog.records)


@pytest.mark.asyncio
async def test_no_admin_scope_without_admin_id():
    bot = AsyncMock()
    await setup_bot_commands(bot, 0)
    assert not any(
        isinstance(c.kwargs["scope"], BotCommandScopeChat)
        for c in bot.set_my_commands.await_args_list
    )
