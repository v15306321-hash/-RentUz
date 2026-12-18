"""Проверки админ-панели кнопок меню (/buttons): python -m pytest tests (из папки RentUz/bot).

Бот работает целиком (create_dispatcher из bot.py), но без интернета и без базы:
- вместо Telegram — поддельная сессия aiogram, она только запоминает, что бот «отправил»;
- вместо PostgreSQL — словари в памяти (настройки, состояния диалогов, пользователи).
Апдейты подаются через Dispatcher.feed_update, как будто их прислал Telegram."""
from __future__ import annotations

import itertools
import json
from datetime import datetime, timezone

import pytest
from aiogram import Bot
from aiogram.client.session.base import BaseSession
from aiogram.exceptions import TelegramBadRequest
from aiogram.methods import AnswerCallbackQuery, EditMessageText, SendMessage
from aiogram.types import CallbackQuery, Chat, Message, MessageEntity, Update, User

import menu_buttons
from config import OWNER_CHAT_ID
from keyboards import main_menu_keyboard
from localization import tr

CLIENT_ID = 555
_ids = itertools.count(1)


# ------------------------------------------------------------------ подделки

class FakeSession(BaseSession):
    """Ничего не отправляет в Telegram, только складывает вызовы в список."""

    def __init__(self):
        super().__init__()
        self.calls = []
        self.reject_icons = False  # как Telegram без Premium у владельца бота

    async def make_request(self, bot, method, timeout=None):
        self.calls.append(method)
        markup = getattr(method, "reply_markup", None)
        if self.reject_icons and any(getattr(b, "icon_custom_emoji_id", None)
                                     for row in getattr(markup, "keyboard", None) or [] for b in row):
            raise TelegramBadRequest(method=method, message="Bad Request: custom emoji icons are not allowed")
        if isinstance(method, (SendMessage, EditMessageText)):
            return Message(
                message_id=next(_ids), date=datetime.now(timezone.utc),
                chat=Chat(id=method.chat_id or OWNER_CHAT_ID, type="private"), text=method.text,
            )
        return True

    async def stream_content(self, *args, **kwargs):  # pragma: no cover
        raise NotImplementedError

    async def close(self):
        pass


@pytest.fixture
def fake_db(monkeypatch):
    from database import db
    from handlers import fallback, start

    store = {"settings": {}, "fsm": {}}

    async def get_setting(key):
        value = store["settings"].get(key)
        return json.loads(value) if value is not None else None

    async def set_setting(key, value):
        store["settings"][key] = json.dumps(value)  # как в базе: сохраняется копия в JSON

    async def fsm_get(key):
        return store["fsm"].get(key, (None, {}))

    async def fsm_set_state(key, state):
        store["fsm"][key] = (state, store["fsm"].get(key, (None, {}))[1])

    async def fsm_set_data(key, data):
        store["fsm"][key] = (store["fsm"].get(key, (None, {}))[0], dict(data))

    async def get_user(user_id):
        return {"user_id": user_id, "language": "ru"}

    async def nothing(*args, **kwargs):
        return None

    for name, func in [("get_setting", get_setting), ("set_setting", set_setting), ("fsm_get", fsm_get),
                       ("fsm_set_state", fsm_set_state), ("fsm_set_data", fsm_set_data)]:
        monkeypatch.setattr(db, name, func)
    monkeypatch.setattr(start, "get_user", get_user)
    monkeypatch.setattr(start, "update_user", nothing)
    monkeypatch.setattr(fallback, "get_user", get_user)
    monkeypatch.setattr(menu_buttons, "_config", menu_buttons.default_config())
    return store


@pytest.fixture
def bot_env(fake_db):
    from bot import create_dispatcher
    session = FakeSession()
    session.middleware(menu_buttons.IconFallbackMiddleware(OWNER_CHAT_ID))  # как в bot.main()
    bot = Bot(token="123456789:AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA", session=session)
    return bot, create_dispatcher(), session


def _user(user_id):
    return User(id=user_id, is_bot=False, first_name="Тест")


async def send_text(env, text, user_id=OWNER_CHAT_ID, entities=None):
    bot, dp, session = env
    session.calls.clear()
    message = Message(message_id=next(_ids), date=datetime.now(timezone.utc),
                      chat=Chat(id=user_id, type="private"), from_user=_user(user_id), text=text,
                      entities=entities)
    await dp.feed_update(bot, Update(update_id=next(_ids), message=message))
    return list(session.calls)


async def press(env, data, user_id=OWNER_CHAT_ID):
    bot, dp, session = env
    session.calls.clear()
    message = Message(message_id=next(_ids), date=datetime.now(timezone.utc),
                      chat=Chat(id=user_id, type="private"), text="панель")
    callback = CallbackQuery(id=str(next(_ids)), from_user=_user(user_id), chat_instance="ci",
                             data=data, message=message)
    await dp.feed_update(bot, Update(update_id=next(_ids), callback_query=callback))
    return list(session.calls)


def cb(action, key="", value=""):
    from handlers.menu_admin import MenuEdit
    return MenuEdit(action=action, key=key, value=value).pack()


def texts_of(calls):
    return [c.text for c in calls if isinstance(c, (SendMessage, EditMessageText))]


def menu_rows(markup):
    return [[b.text for b in row] for row in markup.keyboard]


# ------------------------------------------------------------------ меню по умолчанию

def test_default_menu_is_unchanged(fake_db):
    """Пока администратор ничего не менял, меню такое же, как раньше."""
    assert menu_rows(main_menu_keyboard("ru")) == [
        [tr("ru", "menu_list")],
        [tr("ru", "menu_search")],
        [tr("ru", "menu_my"), tr("ru", "menu_referral")],
        [tr("ru", "menu_ad"), tr("ru", "menu_fee")],
        [tr("ru", "menu_support"), tr("ru", "menu_language")],
    ]
    assert all(b.style is None for row in main_menu_keyboard("uz").keyboard for b in row)


def test_normalize_drops_garbage():
    config = menu_buttons.normalize({
        "order": ["menu_fee", "unknown", "menu_fee"],
        "buttons": {"menu_fee": {"style": "rainbow", "texts": {"ru": "  ", "xx": "a"}, "hidden": 1}},
    })
    assert config["order"][0] == "menu_fee" and sorted(config["order"]) == sorted(menu_buttons.BUTTON_KEYS)
    assert config["buttons"]["menu_fee"]["style"] is None
    assert config["buttons"]["menu_fee"]["texts"] == {}
    assert config["buttons"]["menu_fee"]["hidden"] is True
    assert menu_buttons.normalize("мусор") == menu_buttons.default_config()


@pytest.mark.asyncio
async def test_style_is_sent_to_telegram(fake_db):
    """Цвет уходит в Telegram полем style у KeyboardButton (Bot API 9.4)."""
    await menu_buttons.set_style("menu_list", "success")
    await menu_buttons.set_style("menu_fee", "danger")
    markup = main_menu_keyboard("ru")
    payload = json.loads(FakeSession().prepare_value(markup, bot=None, files={}))
    assert payload["keyboard"][0][0] == {"text": tr("ru", "menu_list"), "style": "success"}
    assert payload["keyboard"][3][1]["style"] == "danger"
    assert "style" not in payload["keyboard"][1][0]  # обычная кнопка — без поля style


@pytest.mark.asyncio
async def test_text_validation(fake_db):
    with pytest.raises(ValueError):
        await menu_buttons.set_text("menu_fee", "ru", tr("ru", "back"))  # занято «Назад»
    with pytest.raises(ValueError):
        await menu_buttons.set_text("menu_fee", "ru", tr("uz", "menu_ad"))  # текст другой кнопки
    with pytest.raises(ValueError):
        await menu_buttons.set_text("menu_fee", "ru", "x" * 41)
    with pytest.raises(ValueError):
        await menu_buttons.set_text("menu_fee", "ru", "/start")
    assert fake_db["settings"] == {}  # ничего не сохранили


@pytest.mark.asyncio
async def test_cannot_hide_every_button(fake_db):
    for key in menu_buttons.BUTTON_KEYS[:-1]:
        await menu_buttons.toggle_hidden(key)
    with pytest.raises(ValueError):
        await menu_buttons.toggle_hidden(menu_buttons.BUTTON_KEYS[-1])
    assert menu_rows(main_menu_keyboard("ru")) == [[tr("ru", "menu_language")]]


@pytest.mark.asyncio
async def test_failed_save_keeps_menu(fake_db, monkeypatch):
    from database import db

    async def broken(*args):
        raise ConnectionError("база недоступна")

    monkeypatch.setattr(db, "set_setting", broken)
    with pytest.raises(ConnectionError):
        await menu_buttons.set_style("menu_list", "danger")
    assert menu_buttons.style("menu_list") is None


# ------------------------------------------------------------------ панель в боте

@pytest.mark.asyncio
async def test_admin_edits_menu_and_it_survives_restart(bot_env, fake_db):
    calls = await send_text(bot_env, "/buttons")
    assert "Кнопки главного меню" in texts_of(calls)[0]
    panel = calls[0].reply_markup.inline_keyboard
    assert panel[0][0].callback_data == cb("open", "menu_list")

    calls = await press(bot_env, cb("open", "menu_fee"))
    assert "Тарифы" in texts_of(calls)[0]

    # Цвет: зелёный
    calls = await press(bot_env, cb("style", "menu_fee", "success"))
    assert isinstance(calls[0], EditMessageText) and "Зелёный" in calls[0].text
    assert menu_buttons.style("menu_fee") == "success"

    # Текст на русском
    calls = await press(bot_env, cb("text", "menu_fee", "ru"))
    assert "Пришлите новый текст" in texts_of(calls)[0]
    calls = await send_text(bot_env, "💵 Цены")
    assert "Сохранено" in texts_of(calls)[0]
    keyboard = calls[0].reply_markup.keyboard  # админу сразу пришло новое меню
    fee = next(b for row in keyboard for b in row if b.text == "💵 Цены")
    assert fee.style == "success"

    # Скрыть «Рекламу» и поднять «Поддержку» на место выше
    await press(bot_env, cb("hide", "menu_ad"))
    await press(bot_env, cb("up", "menu_support"))
    rows = menu_rows(main_menu_keyboard("ru"))
    assert tr("ru", "menu_ad") not in sum(rows, [])
    assert menu_buttons.order().index("menu_support") < menu_buttons.order().index("menu_fee")

    # «Перезапуск»: память бота очищена, настройки читаются из базы заново
    before = menu_rows(main_menu_keyboard("ru"))
    menu_buttons._config = menu_buttons.default_config()
    assert menu_rows(main_menu_keyboard("ru")) != before
    await menu_buttons.load()
    assert menu_rows(main_menu_keyboard("ru")) == before
    assert menu_buttons.style("menu_fee") == "success"


@pytest.mark.asyncio
async def test_renamed_button_still_works_for_clients(bot_env, fake_db):
    await menu_buttons.set_text("menu_fee", "ru", "💵 Цены")
    fee_start = tr("ru", "fee_info", ad_tariffs="")[:20]

    for text in ("💵 Цены", tr("ru", "menu_fee"), tr("uz", "menu_fee")):  # новая и старые подписи
        calls = await send_text(bot_env, text, user_id=CLIENT_ID)
        assert any(fee_start in t for t in texts_of(calls)), text

    await menu_buttons.set_text("menu_fee", "ru", "💲 Прайс")  # переименовали ещё раз
    calls = await send_text(bot_env, "💵 Цены", user_id=CLIENT_ID)  # у кого-то ещё старая клавиатура
    assert any(fee_start in t for t in texts_of(calls))


@pytest.mark.asyncio
async def test_panel_is_owner_only(bot_env, fake_db):
    calls = await send_text(bot_env, "/buttons", user_id=CLIENT_ID)
    assert "только администратору" in texts_of(calls)[0]

    calls = await press(bot_env, cb("style", "menu_list", "danger"), user_id=CLIENT_ID)
    answer = next(c for c in calls if isinstance(c, AnswerCallbackQuery))
    assert answer.show_alert and "администратора" in answer.text
    assert menu_buttons.style("menu_list") is None
    assert fake_db["settings"] == {}


@pytest.mark.asyncio
async def test_bad_text_and_cancel(bot_env, fake_db):
    await press(bot_env, cb("text", "menu_my", "uz"))
    calls = await send_text(bot_env, tr("ru", "home"))  # «Главное меню» — занято
    assert "уже есть" in texts_of(calls)[0]
    calls = await send_text(bot_env, "/cancel")
    assert "не меняю" in texts_of(calls)[0]
    assert not menu_buttons.is_custom_text("menu_my", "uz")
    # После отмены обычные кнопки снова работают как меню
    calls = await send_text(bot_env, tr("ru", "menu_fee"))
    assert any(tr("ru", "fee_info", ad_tariffs="")[:20] in t for t in texts_of(calls))


@pytest.mark.asyncio
async def test_reset_all(bot_env, fake_db):
    await menu_buttons.set_text("menu_search", "ru", "🔎 Искать жильё")
    await menu_buttons.set_style("menu_search", "primary")
    await menu_buttons.toggle_wide("menu_list")
    await press(bot_env, cb("reset_all"))
    calls = await press(bot_env, cb("reset_all_yes"))
    assert "Кнопки главного меню" in texts_of(calls)[0]
    menu_buttons._config = menu_buttons.default_config()
    await menu_buttons.load()
    assert menu_rows(main_menu_keyboard("ru"))[:2] == [[tr("ru", "menu_list")], [tr("ru", "menu_search")]]
    assert menu_buttons.key_for_text("🔎 Искать жильё") == "menu_search"  # старая подпись помнится


# ------------------------------------------------------------------ смайлик сразу для всех языков

def test_split_emoji_on_all_default_buttons():
    for key in menu_buttons.BUTTON_KEYS:
        for language in ("ru", "uz"):
            head, rest = menu_buttons.split_emoji(tr(language, key))
            assert head and rest and f"{head} {rest}" == tr(language, key)
    assert menu_buttons.split_emoji("Цены") == ("", "Цены")
    assert menu_buttons.split_emoji("- Цены") == ("", "- Цены")


@pytest.mark.asyncio
async def test_emoji_for_all_languages(fake_db):
    await menu_buttons.set_text("menu_fee", "uz", "💰 Narxlar")  # текст на узбекском уже меняли
    await menu_buttons.set_emoji("menu_fee", "💵")
    assert menu_buttons.text("menu_fee", "ru") == "💵 Тарифы"
    assert menu_buttons.text("menu_fee", "uz") == "💵 Narxlar"
    # Старые подписи продолжают работать у клиентов со старым меню
    for old in (tr("ru", "menu_fee"), tr("uz", "menu_fee"), "💰 Narxlar", "💵 Тарифы"):
        assert menu_buttons.key_for_text(old) == "menu_fee", old

    # «-» — исходный смайлик каждого языка; узбекский текст, заданный админом, остаётся
    await menu_buttons.set_emoji("menu_fee", None)
    assert menu_buttons.text("menu_fee", "ru") == tr("ru", "menu_fee")
    assert not menu_buttons.is_custom_text("menu_fee", "ru")
    assert menu_buttons.text("menu_fee", "uz") == "💰 Narxlar"

    # У кнопки языка исходные смайлики на языках разные — каждый возвращается свой
    await menu_buttons.set_emoji("menu_language", "🌐")
    assert menu_buttons.emoji("menu_language", "ru") == menu_buttons.emoji("menu_language", "uz") == "🌐"
    await menu_buttons.set_emoji("menu_language", None)
    assert menu_buttons.text("menu_language", "ru") == tr("ru", "menu_language")
    assert menu_buttons.text("menu_language", "uz") == tr("uz", "menu_language")

    # Текст без смайлика: смайлик просто встаёт в начало
    await menu_buttons.set_text("menu_ad", "ru", "Реклама у нас")
    await menu_buttons.set_emoji("menu_ad", "📣")
    assert menu_buttons.text("menu_ad", "ru") == "📣 Реклама у нас"

    # После «перезапуска» всё на месте
    saved = menu_buttons.snapshot()
    menu_buttons._config = menu_buttons.default_config()
    await menu_buttons.load()
    assert menu_buttons.snapshot() == saved


@pytest.mark.asyncio
async def test_emoji_rejects_letters_digits_spaces(fake_db):
    for bad in ("a", "Привет", "5", "🏠 дом", "🏠 🏠", "1️⃣", "!!", ""):
        with pytest.raises(ValueError):
            await menu_buttons.set_emoji("menu_fee", bad)
    assert fake_db["settings"] == {}


@pytest.mark.asyncio
async def test_emoji_respects_taken_texts(fake_db):
    await menu_buttons.set_text("menu_my", "ru", "Скидки -30%")
    before = menu_buttons.snapshot()
    with pytest.raises(ValueError) as error:  # получилось бы «🎁 Скидки -30%» — как у кнопки скидок
        await menu_buttons.set_emoji("menu_my", "🎁")
    assert "🇷🇺" in str(error.value)
    assert menu_buttons.snapshot() == before  # ни один язык не поменялся


@pytest.mark.asyncio
async def test_emoji_in_bot_panel(bot_env, fake_db):
    calls = await press(bot_env, cb("open", "menu_search"))
    labels = [b.text for row in calls[0].reply_markup.inline_keyboard for b in row]
    assert "😀 Смайлик для всех языков" in labels

    calls = await press(bot_env, cb("emoji", "menu_search"))
    assert "Пришлите один смайлик" in texts_of(calls)[0]
    calls = await send_text(bot_env, "дом")
    assert "без букв, цифр и пробелов" in texts_of(calls)[0]
    calls = await send_text(bot_env, "🏡")
    assert "на всех языках" in texts_of(calls)[0]
    assert menu_buttons.text("menu_search", "ru") == "🏡 Найти недвижимость"
    assert menu_buttons.text("menu_search", "uz") == "🏡 Ko'chmas mulk qidirish"

    # Клиент с новым и со старым меню попадает в поиск
    for text in ("🏡 Найти недвижимость", tr("ru", "menu_search")):
        calls = await send_text(bot_env, text, user_id=CLIENT_ID)
        assert tr("ru", "search_city_prompt") in texts_of(calls), text

    await press(bot_env, cb("emoji", "menu_search"))
    calls = await send_text(bot_env, "-")
    assert "исходный" in texts_of(calls)[0]
    assert menu_buttons.text("menu_search", "ru") == tr("ru", "menu_search")

    await press(bot_env, cb("emoji", "menu_search"))
    calls = await send_text(bot_env, "/cancel")
    assert "не меняю" in texts_of(calls)[0]



# ------------------------------------------------------------------ премиум-смайлик (icon_custom_emoji_id)

PREMIUM_ID = "5368324170671202286"


def premium(emoji_char="🔥", custom_id=PREMIUM_ID):
    """Как Telegram присылает премиум-смайлик: обычный символ + сущность custom_emoji."""
    length = len(emoji_char.encode("utf-16-le")) // 2
    return [MessageEntity(type="custom_emoji", offset=0, length=length, custom_emoji_id=custom_id)]


def button_of(markup, key_text):
    return next(b for row in markup.keyboard for b in row if b.text == key_text)


@pytest.mark.asyncio
async def test_premium_emoji_from_panel(bot_env, fake_db):
    await menu_buttons.set_style("menu_search", "success")
    await press(bot_env, cb("emoji", "menu_search"))
    calls = await send_text(bot_env, "🔥", entities=premium())
    assert "Премиум-смайлик" in texts_of(calls)[0]

    # На кнопке — премиум-значок И обычный смайлик в тексте: Telegram может молча не нарисовать
    # значок (так и было вживую), и тогда кнопка не должна остаться без смайлика. Цвет на месте.
    btn = button_of(calls[0].reply_markup, "🔥 Найти недвижимость")
    assert btn.icon_custom_emoji_id == PREMIUM_ID and btn.style == "success"
    uz = button_of(main_menu_keyboard("uz"), "🔥 Ko'chmas mulk qidirish")
    assert uz.icon_custom_emoji_id == PREMIUM_ID
    payload = json.loads(FakeSession().prepare_value(main_menu_keyboard("ru"), bot=None, files={}))
    assert {"text": "🔥 Найти недвижимость", "style": "success",
            "icon_custom_emoji_id": PREMIUM_ID} in sum(payload["keyboard"], [])
    assert menu_buttons.text("menu_search", "ru") == "🔥 Найти недвижимость"
    assert "премиум" in card_text_for("menu_search")
    # Админу честно сказано, что увидят клиенты
    assert "Что видят клиенты" in texts_of(calls)[0] and "Что видят клиенты" in card_text_for("menu_search")

    # Бот понимает и текст без смайлика (премиум-кнопка), и с обычным, и самый старый
    for text in ("Найти недвижимость", "🔥 Найти недвижимость", tr("ru", "menu_search"), "Ko'chmas mulk qidirish"):
        calls = await send_text(bot_env, text, user_id=CLIENT_ID)
        assert tr("ru", "search_city_prompt") in texts_of(calls), text

    # Переживает перезапуск
    menu_buttons._config = menu_buttons.default_config()
    await menu_buttons.load()
    assert menu_buttons.icon("menu_search") == {"id": PREMIUM_ID, "emoji": "🔥"}


def card_text_for(key):
    from handlers.menu_admin import card_text
    return card_text(key)


@pytest.mark.asyncio
async def test_premium_rejected_falls_back_to_plain_emoji(bot_env, fake_db):
    bot, dp, session = bot_env
    await menu_buttons.set_emoji("menu_search", "🔥", custom_emoji_id=PREMIUM_ID)
    session.reject_icons = True

    calls = await send_text(bot_env, tr("ru", "menu_fee"), user_id=CLIENT_ID)  # бот отвечает с меню
    sends = [c for c in calls if isinstance(c, SendMessage)]
    assert len(sends) == 3  # отклонённая попытка, повтор с обычными смайликами, сообщение админу
    retry = sends[1]
    assert retry.chat_id == CLIENT_ID
    plain = button_of(retry.reply_markup, "🔥 Найти недвижимость")
    assert plain.icon_custom_emoji_id is None
    notice = sends[2]
    assert notice.chat_id == OWNER_CHAT_ID and "Telegram Premium" in notice.text
    assert menu_buttons.icons_failed()
    assert "не принял премиум-значок" in card_text_for("menu_search")

    # Дальше меню сразу с обычным смайликом, админу больше не пишем
    calls = await send_text(bot_env, tr("ru", "menu_fee"), user_id=CLIENT_ID)
    sends = [c for c in calls if isinstance(c, SendMessage)]
    assert len(sends) == 1 and button_of(sends[0].reply_markup, "🔥 Найти недвижимость")

    # Отметка сохранилась в базе
    menu_buttons._config = menu_buttons.default_config()
    await menu_buttons.load()
    assert menu_buttons.icons_failed()

    # Админ ставит премиум-смайлик заново — значки пробуем снова
    await menu_buttons.set_emoji("menu_search", "⭐", custom_emoji_id="777")
    assert not menu_buttons.icons_failed() and menu_buttons.icon_active("menu_search")


@pytest.mark.asyncio
async def test_other_errors_are_not_hidden(bot_env, fake_db):
    """Если сообщение не проходит и без значков — это не из-за премиума: ошибку не глотаем."""
    from aiogram.methods import SendMessage as SM

    async def always_bad(bot, method):
        raise TelegramBadRequest(method=method, message="Bad Request: chat not found")

    await menu_buttons.set_emoji("menu_search", "🔥", custom_emoji_id=PREMIUM_ID)
    mw = menu_buttons.IconFallbackMiddleware(OWNER_CHAT_ID)
    with pytest.raises(TelegramBadRequest):
        await mw(always_bad, None, SM(chat_id=CLIENT_ID, text="x", reply_markup=main_menu_keyboard("ru")))
    assert not menu_buttons.icons_failed()


@pytest.mark.asyncio
async def test_premium_reset_and_plain_emoji(bot_env, fake_db):
    await menu_buttons.set_emoji("menu_search", "🔥", custom_emoji_id=PREMIUM_ID)
    await press(bot_env, cb("emoji", "menu_search"))
    await send_text(bot_env, "-")
    assert menu_buttons.icon("menu_search") is None
    assert menu_buttons.text("menu_search", "ru") == tr("ru", "menu_search")
    btn = button_of(main_menu_keyboard("ru"), tr("ru", "menu_search"))
    assert btn.icon_custom_emoji_id is None
    # У клиентов с премиум-кнопкой на экране кнопка всё ещё срабатывает
    for text in ("Найти недвижимость", "🔥 Найти недвижимость"):
        assert menu_buttons.key_for_text(text) == "menu_search", text

    # Обычный смайлик после премиума убирает значок
    await menu_buttons.set_emoji("menu_ad", "⭐", custom_emoji_id=PREMIUM_ID)
    await menu_buttons.set_emoji("menu_ad", "📣")
    assert menu_buttons.icon("menu_ad") is None
    assert button_of(main_menu_keyboard("ru"), "📣 Реклама").icon_custom_emoji_id is None


@pytest.mark.asyncio
async def test_premium_respects_taken_texts(fake_db):
    await menu_buttons.set_text("menu_fee", "ru", "Найти недвижимость")
    before = menu_buttons.snapshot()
    with pytest.raises(ValueError):  # без смайлика кнопка поиска совпала бы с «Тарифами»
        await menu_buttons.set_emoji("menu_search", "🔥", custom_emoji_id=PREMIUM_ID)
    assert menu_buttons.snapshot() == before
    await menu_buttons.set_emoji("menu_search", "🔥")  # обычный смайлик — можно

    menu_buttons._config = menu_buttons.default_config()  # чистое меню (старые подписи тоже заняты)
    await menu_buttons.set_emoji("menu_search", "🔥", custom_emoji_id=PREMIUM_ID)
    with pytest.raises(ValueError):  # и наоборот: текст «Найти недвижимость» уже занят премиум-кнопкой
        await menu_buttons.set_text("menu_fee", "ru", "Найти недвижимость")


@pytest.mark.asyncio
async def test_panel_rejects_several_premium_emoji(bot_env, fake_db):
    await press(bot_env, cb("emoji", "menu_fee"))
    entities = premium("🔥") + [MessageEntity(type="custom_emoji", offset=2, length=2, custom_emoji_id="2")]
    calls = await send_text(bot_env, "🔥🔥", entities=entities)
    assert "один премиум-смайлик" in texts_of(calls)[0]
    assert menu_buttons.icon("menu_fee") is None


def every_button(markup):
    return [b for row in markup.keyboard for b in row]


@pytest.mark.asyncio
async def test_premium_never_leaves_button_without_emoji(bot_env, fake_db):
    await menu_buttons.set_emoji("menu_search", "🔥", custom_emoji_id=PREMIUM_ID)
    # По умолчанию каждая кнопка с премиум-значком несёт и обычный смайлик
    for language in ("ru", "uz"):
        for btn in every_button(main_menu_keyboard(language)):
            if btn.icon_custom_emoji_id:
                assert menu_buttons.split_emoji(btn.text)[0] == "🔥", btn.text

    # Админ видит значок и убирает обычный смайлик — тогда текст без смайлика
    calls = await press(bot_env, cb("icons_only", "menu_search", "1"))
    assert menu_buttons.icons_only()
    assert any(isinstance(c, SendMessage) and c.reply_markup for c in calls)  # сразу показали меню
    btn = button_of(main_menu_keyboard("ru"), "Найти недвижимость")
    assert btn.icon_custom_emoji_id == PREMIUM_ID
    assert "только премиум-значок" in card_text_for("menu_search")
    # Обе подписи по-прежнему работают
    for text in ("Найти недвижимость", "🔥 Найти недвижимость"):
        calls = await send_text(bot_env, text, user_id=CLIENT_ID)
        assert tr("ru", "search_city_prompt") in texts_of(calls), text
    # Переживает перезапуск
    menu_buttons._config = menu_buttons.default_config()
    await menu_buttons.load()
    assert menu_buttons.icons_only()

    # Значок пропал — админ возвращает обычный смайлик
    await press(bot_env, cb("icons_only", "menu_search", "0"))
    assert not menu_buttons.icons_only()
    assert button_of(main_menu_keyboard("ru"), "🔥 Найти недвижимость").icon_custom_emoji_id == PREMIUM_ID

    # Новый премиум-смайлик снова включает надёжный режим (со смайликом в тексте)
    await menu_buttons.set_icons_only(True)
    await menu_buttons.set_emoji("menu_search", "⭐", custom_emoji_id="999")
    assert not menu_buttons.icons_only()
    assert button_of(main_menu_keyboard("ru"), "⭐ Найти недвижимость").icon_custom_emoji_id == "999"


@pytest.mark.asyncio
async def test_plain_markup_does_not_double_emoji(bot_env, fake_db):
    await menu_buttons.set_emoji("menu_search", "🔥", custom_emoji_id=PREMIUM_ID)
    plain = menu_buttons.plain_markup(main_menu_keyboard("ru"))
    btn = button_of(plain, "🔥 Найти недвижимость")
    assert btn.icon_custom_emoji_id is None
    await menu_buttons.set_icons_only(True)
    plain = menu_buttons.plain_markup(main_menu_keyboard("ru"))
    assert button_of(plain, "🔥 Найти недвижимость").icon_custom_emoji_id is None


# ------------------------------------------------------------------ автоперевод (🌐 Текст на всех языках)

import asyncio  # noqa: E402

import menu_translate  # noqa: E402


@pytest.fixture
def ai(monkeypatch):
    """Подменяем нейросеть: ответ задаётся в ai.answer, вызовы пишутся в ai.calls."""
    class AI:
        answer: dict | Exception = {}
        calls: list = []

    state = AI()
    state.calls = []

    async def fake_translate(text, languages, limit=40):
        state.calls.append((text, list(languages)))
        if isinstance(state.answer, Exception):
            raise state.answer
        return dict(state.answer)

    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(menu_translate, "translate", fake_translate)
    return state


@pytest.mark.asyncio
async def test_translate_without_key_says_so(bot_env, fake_db, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    calls = await press(bot_env, cb("translate", "menu_ad"))
    assert any("GEMINI_API_KEY" in t for t in texts_of(calls))
    # Состояние не включилось: следующий текст — обычное сообщение, кнопка не изменилась
    await send_text(bot_env, "📢 Реклама у нас")
    assert menu_buttons.text("menu_ad", "ru") == tr("ru", "menu_ad")
    assert "🌐 Текст на всех языках (автоперевод)" in str(card_text_keyboard("menu_ad"))


def card_text_keyboard(key):
    from handlers.menu_admin import card_keyboard
    return [b.text for row in card_keyboard(key).inline_keyboard for b in row]


@pytest.mark.asyncio
async def test_translate_full_with_emoji(bot_env, fake_db, ai):
    ai.answer = {"uz": "Uyni ijaraga berish"}
    await press(bot_env, cb("translate", "menu_ad"))
    calls = await send_text(bot_env, "🏠 Сдать квартиру")
    assert ai.calls == [("Сдать квартиру", ["uz"])]  # смайлик не отправляем в перевод
    assert menu_buttons.text("menu_ad", "ru") == "🏠 Сдать квартиру"
    assert menu_buttons.text("menu_ad", "uz") == "🏠 Uyni ijaraga berish"
    assert "✅ Сохранено" in texts_of(calls)[-2] and "Не удалось" not in texts_of(calls)[-2]
    for text in ("🏠 Сдать квартиру", "🏠 Uyni ijaraga berish", tr("ru", "menu_ad")):
        assert menu_buttons.key_for_text(text) == "menu_ad", text

    # Без смайлика в тексте — остаётся нынешний смайлик кнопки
    await press(bot_env, cb("translate", "menu_ad"))
    ai.answer = {"uz": "🙂 Ijaraga berish"}  # смайлик от нейросети не нужен — заменится нашим
    await send_text(bot_env, "Сдать жильё")
    assert menu_buttons.text("menu_ad", "ru") == "🏠 Сдать жильё"
    assert menu_buttons.text("menu_ad", "uz") == "🏠 Ijaraga berish"


@pytest.mark.asyncio
async def test_translate_partial_failure_keeps_old_text(bot_env, fake_db, ai):
    ai.answer = {}  # нейросеть не перевела
    await press(bot_env, cb("translate", "menu_ad"))
    calls = await send_text(bot_env, "🏠 Сдать квартиру")
    assert menu_buttons.text("menu_ad", "ru") == "🏠 Сдать квартиру"
    assert menu_buttons.text("menu_ad", "uz") == tr("uz", "menu_ad")
    assert "⚠️ Не удалось перевести: 🇺🇿 узбекский" in texts_of(calls)[-2]

    # Перевод совпал с другой кнопкой — его не ставим и объясняем почему
    fee_emoji, fee_uz = menu_buttons.split_emoji(tr("uz", "menu_fee"))
    ai.answer = {"uz": fee_uz}
    await press(bot_env, cb("translate", "menu_ad"))
    calls = await send_text(bot_env, f"{fee_emoji} Свой текст")
    assert menu_buttons.text("menu_ad", "ru") == f"{fee_emoji} Свой текст"
    assert menu_buttons.text("menu_ad", "uz") == tr("uz", "menu_ad")  # прежний
    assert "уже есть у другой кнопки" in texts_of(calls)[-2]
    assert menu_buttons.key_for_text(tr("uz", "menu_fee")) == "menu_fee"


@pytest.mark.asyncio
async def test_translate_ai_down_does_not_crash(bot_env, fake_db, ai):
    ai.answer = RuntimeError("Gemini упал")
    await press(bot_env, cb("translate", "menu_ad"))
    calls = await send_text(bot_env, "🏠 Сдать квартиру")
    assert menu_buttons.text("menu_ad", "ru") == "🏠 Сдать квартиру"
    assert menu_buttons.text("menu_ad", "uz") == tr("uz", "menu_ad")
    assert any("Не удалось перевести" in t for t in texts_of(calls))


@pytest.mark.asyncio
async def test_translate_too_long_and_reset(bot_env, fake_db, ai):
    ai.answer = {"uz": "Uyni ijaraga berish"}
    await press(bot_env, cb("translate", "menu_ad"))
    calls = await send_text(bot_env, "🏠 " + "очень " * 10)
    assert "Слишком длинно" in texts_of(calls)[0]
    assert ai.calls == []  # нейросеть даже не спрашивали
    # Всё ещё ждём текст — присылаем нормальный
    await send_text(bot_env, "🏠 Сдать квартиру")
    assert menu_buttons.text("menu_ad", "uz") == "🏠 Uyni ijaraga berish"

    # «-» — стандартные тексты на всех языках, смайлик остаётся
    await press(bot_env, cb("translate", "menu_ad"))
    calls = await send_text(bot_env, "-")
    assert menu_buttons.text("menu_ad", "ru") == "🏠 Реклама"
    assert menu_buttons.text("menu_ad", "uz") == "🏠 Reklama"
    assert "Вернул стандартные тексты" in texts_of(calls)[0]


@pytest.mark.asyncio
async def test_translate_new_plain_emoji_drops_premium(bot_env, fake_db, ai):
    await menu_buttons.set_emoji("menu_ad", "🔥", custom_emoji_id=PREMIUM_ID)
    ai.answer = {"uz": "Reklama joylash"}
    await press(bot_env, cb("translate", "menu_ad"))
    await send_text(bot_env, "Разместить рекламу")  # без смайлика — премиум остаётся
    assert menu_buttons.icon("menu_ad") == {"id": PREMIUM_ID, "emoji": "🔥"}
    assert menu_buttons.text("menu_ad", "uz") == "🔥 Reklama joylash"
    await press(bot_env, cb("translate", "menu_ad"))
    calls = await send_text(bot_env, "🏠 Разместить рекламу")  # другой смайлик — премиум убираем
    assert menu_buttons.icon("menu_ad") is None
    assert any("Премиум-смайлик убран" in t for t in texts_of(calls))


class _FakeCompletions:
    def __init__(self, answers):
        self.answers = answers
        self.models = []

    async def create(self, model, messages, **kwargs):
        self.models.append(model)
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        if answer == "slow":
            await asyncio.sleep(5)

        class R:
            pass
        r = R()
        msg = R()
        msg.content = answer
        choice = R()
        choice.message = msg
        r.choices = [choice]
        return r


def _fake_client(monkeypatch, answers):
    completions = _FakeCompletions(answers)

    class Chat:
        pass

    class Client:
        chat = Chat()
    Client.chat.completions = completions
    monkeypatch.setattr(menu_translate, "_get_client", lambda: Client)
    return completions


@pytest.mark.asyncio
async def test_translate_module_models_json_and_timeout(monkeypatch):
    monkeypatch.setenv("GEMINI_MODELS", "m1,m2")
    # первая модель упала — отвечает вторая, JSON в ```json … ```
    completions = _fake_client(monkeypatch, [RuntimeError("404"), '```json\n{"uz": " Uy  ijarasi "}\n```'])
    assert await menu_translate.translate("Аренда", ["uz"]) == {"uz": "Uy ijarasi"}
    assert completions.models == ["m1", "m2"]
    # мусор вместо JSON — пусто, без ошибки
    _fake_client(monkeypatch, ["не json", "[]"])
    assert await menu_translate.translate("Аренда", ["uz"]) == {}
    # дольше таймаута — пусто
    monkeypatch.setattr(menu_translate, "TIMEOUT", 0.1)
    _fake_client(monkeypatch, ["slow", "slow"])
    assert await menu_translate.translate("Аренда", ["uz"]) == {}


@pytest.mark.asyncio
async def test_translate_module_without_key(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    assert not menu_translate.is_configured()
    with pytest.raises(menu_translate.TranslateUnavailable):
        await menu_translate.translate("Аренда", ["uz"])
