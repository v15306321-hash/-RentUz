# bot.py
"""Точка входа.

На Render (есть RENDER_EXTERNAL_URL) бот работает через webhook и сам открывает
порт $PORT — так Render не считает сервис «упавшим». На своём компьютере (адреса
нет) бот работает через polling, а API для сайта доступно на http://localhost:8080."""
import asyncio
import hashlib
import logging

from aiogram import Bot, Dispatcher
from aiogram.types import ErrorEvent
from aiohttp import web

from config import BOT_TOKEN, PORT, WEBHOOK_BASE_URL, WEBHOOK_SECRET
from database.db import close_db, init_db
from database.fsm_storage import PostgresStorage
from handlers import admin, advertising, fallback, menu_admin, my_listings, payment, start
from localization import tr
from security import FloodMiddleware, monitor
from web.server import build_app

log = logging.getLogger("bot")


def create_dispatcher() -> Dispatcher:
    dp = Dispatcher(storage=PostgresStorage())
    from config import OWNER_CHAT_ID
    dp.update.outer_middleware(FloodMiddleware(OWNER_CHAT_ID))  # антифлуд: защита от ботов
    dp.update.outer_middleware(OwnerCommandsMiddleware(OWNER_CHAT_ID))  # меню команд владельца
    # Порядок важен: в start — команды и кнопки главного меню (работают с любого шага).
    dp.include_router(admin.router)  # команды администратора — первыми, работают с любого шага
    dp.include_router(menu_admin.router)  # /buttons — панель кнопок меню (до меню и анкет)
    dp.include_router(start.router)
    dp.include_router(payment.router)
    dp.include_router(advertising.router)
    dp.include_router(my_listings.router)
    dp.include_router(fallback.router)  # всегда последним

    @dp.errors()
    async def on_error(event: ErrorEvent) -> bool:
        log.exception("Update handling failed: %s", event.exception, exc_info=event.exception)
        update = event.update
        target = update.message or (update.callback_query.message if update.callback_query else None)
        try:
            if update.callback_query:
                await update.callback_query.answer()
            if target:
                await target.answer(tr("ru", "error_generic"))
        except Exception:
            pass
        return True

    return dp


async def reminders_loop(bot: Bot) -> None:
    """Раз в 30 минут: напоминания владельцам «Объявление ещё актуально?» (через 25 дней)."""
    from handlers.my_listings import send_due_reminders
    while True:
        try:
            sent = await send_due_reminders(bot)
            if sent:
                log.info("Sent %s listing reminders", sent)
        except Exception:
            log.exception("Reminder loop failed")
        await asyncio.sleep(1800)


def _base_commands():
    from aiogram.types import BotCommand
    return [BotCommand(command="start", description="Главное меню / Asosiy menyu")]


def _owner_commands():
    from aiogram.types import BotCommand
    return _base_commands() + [
        BotCommand(command="stats", description="📊 Статистика"),
        BotCommand(command="buttons", description="🎛 Кнопки меню: текст, цвет, порядок"),
        BotCommand(command="channels", description="📡 Проверить каналы"),
        BotCommand(command="unpublish", description="🗑 Снять объявление: /unpublish R-12"),
        BotCommand(command="myid", description="Мой Telegram ID"),
    ]


# Меню команд владельца не поставилось (например, «chat not found»: владелец ещё не писал
# боту или чат был удалён). Тогда пробуем снова, когда владелец напишет боту.
OWNER_RETRY_LIMIT = 3  # попыток за один запуск бота — чтобы не дёргать Telegram на каждое сообщение
_owner_commands_pending = False
_owner_retries_left = OWNER_RETRY_LIMIT


async def set_owner_commands(bot: Bot) -> bool:
    """Админ-команды в меню только в чате владельца. True — получилось."""
    global _owner_commands_pending
    from aiogram.types import BotCommandScopeChat
    from config import OWNER_CHAT_ID
    try:
        await bot.set_my_commands(_owner_commands(), scope=BotCommandScopeChat(chat_id=OWNER_CHAT_ID))
    except Exception as exc:
        _owner_commands_pending = True
        log.warning("Could not set owner commands (will retry when the owner writes): %s", exc)
        return False
    _owner_commands_pending = False
    return True


async def set_commands(bot: Bot) -> None:
    """Кнопка «Меню» слева от поля ввода: /start для всех, админ-команды только владельцу.
    Две отдельные попытки: если чат владельца не найден, общее меню всё равно ставится."""
    from aiogram.types import BotCommandScopeDefault
    try:
        await bot.set_my_commands(_base_commands(), scope=BotCommandScopeDefault())
    except Exception as exc:
        log.warning("Could not set default bot commands: %s", exc)
    await set_owner_commands(bot)


class OwnerCommandsMiddleware:
    """Если при запуске меню владельца не поставилось — ставим его, как только владелец
    что-нибудь напишет или нажмёт (тогда чат с ботом точно есть). На /start владельца
    меню обновляем всегда — так его легко вернуть. Обновление никогда не мешает самому сообщению."""

    def __init__(self, owner_id: int):
        self.owner_id = owner_id

    async def __call__(self, handler, event, data):
        global _owner_retries_left
        user = data.get("event_from_user")
        bot = data.get("bot")
        if user and bot and user.id == self.owner_id:
            message = getattr(event, "message", None)
            words = ((message.text or "") if message else "").split(maxsplit=1)
            is_start = bool(words) and words[0].split("@")[0].lower() == "/start"
            if is_start or (_owner_commands_pending and _owner_retries_left > 0):
                if not is_start:
                    _owner_retries_left -= 1
                if await set_owner_commands(bot):
                    log.info("Owner commands set")
        return await handler(event, data)


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    await init_db()
    import menu_buttons
    await menu_buttons.load()  # кнопки меню, настроенные администратором (/buttons)
    from config import CRYPTO_PAY_ENABLED
    if CRYPTO_PAY_ENABLED:
        from services.crypto_pay import check_token
        log.info("Crypto Pay token check: %s", await check_token())
    else:
        log.info("Crypto Pay is disabled (CRYPTO_PAY_ENABLED=off)")

    bot = Bot(token=BOT_TOKEN)
    dp = create_dispatcher()
    from config import OWNER_CHAT_ID
    # Премиум-смайлики на кнопках меню: если Telegram их не примет — меню уйдёт с обычными смайликами.
    bot.session.middleware(menu_buttons.IconFallbackMiddleware(OWNER_CHAT_ID))
    monitor.attach(lambda text: bot.send_message(OWNER_CHAT_ID, text))  # оповещения о всплеске атак
    secret = WEBHOOK_SECRET or hashlib.sha256(BOT_TOKEN.encode()).hexdigest()[:48]
    use_webhook = bool(WEBHOOK_BASE_URL)

    app = build_app(bot, dp, public_url=WEBHOOK_BASE_URL, webhook_secret=secret if use_webhook else None)
    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner, host="0.0.0.0", port=PORT).start()
    log.info("HTTP server listening on port %s", PORT)

    await set_commands(bot)
    reminders = asyncio.create_task(reminders_loop(bot))

    try:
        if use_webhook:
            await bot.set_webhook(
                f"{WEBHOOK_BASE_URL}/webhook",
                secret_token=secret,
                allowed_updates=dp.resolve_used_update_types(),
            )
            log.info("Webhook mode: %s/webhook", WEBHOOK_BASE_URL)
            await asyncio.Event().wait()
        else:
            await bot.delete_webhook(drop_pending_updates=False)
            log.info("Polling mode (local run)")
            await dp.start_polling(bot)
    finally:
        reminders.cancel()
        await runner.cleanup()
        await bot.session.close()
        await close_db()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        print("Бот остановлен.")
