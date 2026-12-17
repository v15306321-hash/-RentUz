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
from aiogram.methods import AnswerCallbackQuery, EditMessageText, SendMessage
from aiogram.types import CallbackQuery, Chat, Message, Update, User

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

    async def make_request(self, bot, method, timeout=None):
        self.calls.append(method)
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
    bot = Bot(token="123456789:AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA", session=session)
    return bot, create_dispatcher(), session


def _user(user_id):
    return User(id=user_id, is_bot=False, first_name="Тест")


async def send_text(env, text, user_id=OWNER_CHAT_ID):
    bot, dp, session = env
    session.calls.clear()
    message = Message(message_id=next(_ids), date=datetime.now(timezone.utc),
                      chat=Chat(id=user_id, type="private"), from_user=_user(user_id), text=text)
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
