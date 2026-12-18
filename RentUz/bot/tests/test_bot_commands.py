"""Меню команд («Меню» слева от поля ввода): /start для всех, админ-команды владельцу.
Если чат владельца не найден при запуске, меню владельца ставится, когда он напишет боту."""
from __future__ import annotations

import pytest
from aiogram.exceptions import TelegramBadRequest
from aiogram.methods import SetMyCommands
from aiogram.types import BotCommandScopeChat, BotCommandScopeDefault

import bot as bot_module
from config import OWNER_CHAT_ID
from test_menu_buttons import CLIENT_ID, FakeSession, bot_env, fake_db, press, send_text  # noqa: F401


class ChatNotFoundSession(FakeSession):
    """Как Telegram, когда владелец ещё не открывал чат с ботом."""

    def __init__(self):
        super().__init__()
        self.owner_chat_exists = False

    async def make_request(self, bot, method, timeout=None):
        if (isinstance(method, SetMyCommands) and isinstance(method.scope, BotCommandScopeChat)
                and not self.owner_chat_exists):
            self.calls.append(method)
            raise TelegramBadRequest(method=method, message="Bad Request: chat not found")
        return await super().make_request(bot, method, timeout)


def command_calls(calls, scope_type):
    return [c for c in calls if isinstance(c, SetMyCommands) and isinstance(c.scope, scope_type)]


@pytest.fixture(autouse=True)
def _reset_owner_state(monkeypatch):
    monkeypatch.setattr(bot_module, "_owner_commands_pending", False)
    monkeypatch.setattr(bot_module, "_owner_retries_left", bot_module.OWNER_RETRY_LIMIT)


@pytest.mark.asyncio
async def test_owner_commands_retry_after_chat_not_found(bot_env):
    bot, dp, _ = bot_env
    session = ChatNotFoundSession()
    bot.session = session
    bot_env = (bot, dp, session)

    await bot_module.set_commands(bot)
    # Общее меню поставилось, хотя меню владельца не получилось
    default = command_calls(session.calls, BotCommandScopeDefault)
    assert len(default) == 1 and [c.command for c in default[0].commands] == ["start"]
    assert len(command_calls(session.calls, BotCommandScopeChat)) == 1
    assert bot_module._owner_commands_pending

    # Клиент пишет — меню владельца не трогаем
    calls = await send_text(bot_env, "привет", user_id=CLIENT_ID)
    assert command_calls(calls, BotCommandScopeChat) == []

    # Владелец написал — чат теперь есть, меню ставится, а сообщение обработано как обычно
    session.owner_chat_exists = True
    calls = await send_text(bot_env, "/buttons")
    owner = command_calls(calls, BotCommandScopeChat)
    assert len(owner) == 1 and owner[0].scope.chat_id == OWNER_CHAT_ID
    names = [c.command for c in owner[0].commands]
    assert names[0] == "start" and {"stats", "buttons", "channels", "unpublish", "myid"} <= set(names)
    assert any(not isinstance(c, SetMyCommands) for c in calls)  # бот ответил на /buttons
    assert not bot_module._owner_commands_pending

    # Дальше — больше не ставим на каждое сообщение
    calls = await send_text(bot_env, "/buttons")
    assert command_calls(calls, BotCommandScopeChat) == []


@pytest.mark.asyncio
async def test_owner_retry_is_limited_and_never_breaks_messages(bot_env):
    bot, dp, _ = bot_env
    session = ChatNotFoundSession()
    bot.session = session
    bot_env = (bot, dp, session)
    await bot_module.set_commands(bot)

    tries = 0
    for _ in range(bot_module.OWNER_RETRY_LIMIT + 2):
        calls = await send_text(bot_env, "/buttons")
        tries += len(command_calls(calls, BotCommandScopeChat))
        assert any(not isinstance(c, SetMyCommands) for c in calls)  # сообщение всё равно обработано
    assert tries == bot_module.OWNER_RETRY_LIMIT

    # Нажатие кнопки владельцем тоже считается, а /start владельца обновляет меню всегда
    session.owner_chat_exists = True
    calls = await send_text(bot_env, "/start")
    assert len(command_calls(calls, BotCommandScopeChat)) == 1
    calls = await send_text(bot_env, "/start")
    assert len(command_calls(calls, BotCommandScopeChat)) == 1


@pytest.mark.asyncio
async def test_owner_callback_triggers_retry(bot_env):
    bot, dp, _ = bot_env
    session = ChatNotFoundSession()
    bot.session = session
    bot_env = (bot, dp, session)
    await bot_module.set_commands(bot)
    session.owner_chat_exists = True
    calls = await press(bot_env, "mb:list::")
    assert len(command_calls(calls, BotCommandScopeChat)) == 1
    assert not bot_module._owner_commands_pending
