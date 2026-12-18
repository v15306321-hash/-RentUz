"""Настройки кнопок главного меню (обычная клавиатура под полем ввода).

Администратор меняет их прямо в боте командой /buttons: текст (со смайликом)
на русском и узбекском, цвет, место в меню, ширину и видимость.
Настройки лежат в базе (таблица bot_settings), поэтому переживают перезапуск.

Цвет — поле style у KeyboardButton (Bot API 9.4): синий primary, зелёный success,
красный danger. В Telegram, обновлённом после февраля 2026, кнопки цветные,
в старых версиях — обычные.

Премиум-смайлик — поле icon_custom_emoji_id у KeyboardButton (тоже Bot API 9.4):
значок перед текстом кнопки. Работает, только если у владельца бота есть
Telegram Premium. Telegram может молча не нарисовать значок (проверено вживую:
клиент получил кнопку без значка и без ошибки), поэтому обычный смайлик остаётся
в тексте кнопки, пока админ сам не нажмёт «Вижу значок — убрать обычный смайлик».
Если Telegram отклонит такую клавиатуру с ошибкой, IconFallbackMiddleware
отправит меню заново с обычным смайликом и один раз сообщит администратору."""
from __future__ import annotations

import copy
import logging
import unicodedata

from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Filter
from aiogram.methods import SendMessage
from aiogram.types import KeyboardButton, Message, ReplyKeyboardMarkup

from localization import LANGUAGES, TRANSLATIONS, all_variants, tr

log = logging.getLogger(__name__)

SETTING_KEY = "main_menu"
MAX_TEXT = 40       # длиннее — кнопка обрезается на телефоне
MAX_ALIASES = 20    # сколько старых подписей помнить

# Порядок по умолчанию (как было до админ-панели).
BUTTON_KEYS = [
    "menu_list", "menu_search",
    "menu_my", "menu_referral",
    "menu_ad", "menu_fee",
    "menu_support", "menu_language",
]
DEFAULT_WIDE = {"menu_list", "menu_search"}  # во всю строку; остальные — по две в ряд

# Как кнопка называется в админ-панели (не меняется, даже если поменяли текст).
TITLES = {
    "menu_list": "Подать объявление",
    "menu_search": "Найти недвижимость",
    "menu_my": "Мои объявления",
    "menu_referral": "Скидки (рефералы)",
    "menu_ad": "Реклама",
    "menu_fee": "Тарифы",
    "menu_support": "Поддержка",
    "menu_language": "Смена языка",
}

# Цвета: значение style → подпись в панели. None — обычная кнопка без цвета.
STYLES = {
    "primary": "🔵 Синий",
    "success": "🟢 Зелёный",
    "danger": "🔴 Красный",
    None: "⚪ Обычный",
}

# Старые подписи, которые ещё могут быть на клавиатурах у людей.
LEGACY_TEXTS = {"menu_referral": ["🎁 Скидки -20%", "🎁 Chegirmalar -20%"]}


def _default_button() -> dict:
    # icon — премиум-смайлик для всех языков: {"id": custom_emoji_id, "emoji": запасной обычный смайлик}
    return {"texts": {}, "style": None, "hidden": False, "wide": None, "aliases": [], "icon": None}


def default_config() -> dict:
    return {
        "order": list(BUTTON_KEYS),
        "buttons": {key: _default_button() for key in BUTTON_KEYS},
        "icons_failed": False,  # Telegram не принял премиум-значки (нет Premium у владельца бота)
        # Админ увидел премиум-значок на кнопке и попросил убрать обычный смайлик рядом.
        # По умолчанию False: Telegram может молча не нарисовать значок, и тогда без
        # обычного смайлика кнопка осталась бы совсем без смайлика.
        "icons_only": False,
    }


def normalize(raw) -> dict:
    """Приводит сохранённые настройки к правильному виду; мусор отбрасывает."""
    config = default_config()
    if not isinstance(raw, dict):
        return config
    order = [key for key in raw.get("order") or [] if key in BUTTON_KEYS]
    order = list(dict.fromkeys(order))
    order += [key for key in BUTTON_KEYS if key not in order]
    config["order"] = order
    config["icons_failed"] = bool(raw.get("icons_failed"))
    config["icons_only"] = bool(raw.get("icons_only"))
    buttons = raw.get("buttons") if isinstance(raw.get("buttons"), dict) else {}
    for key in BUTTON_KEYS:
        item = buttons.get(key)
        if not isinstance(item, dict):
            continue
        target = config["buttons"][key]
        texts = item.get("texts") if isinstance(item.get("texts"), dict) else {}
        target["texts"] = {
            lang: str(value).strip()[:MAX_TEXT]
            for lang, value in texts.items()
            if lang in LANGUAGES and isinstance(value, str) and value.strip()
        }
        target["style"] = item.get("style") if item.get("style") in STYLES else None
        target["hidden"] = bool(item.get("hidden"))
        target["wide"] = item.get("wide") if isinstance(item.get("wide"), bool) else None
        aliases = item.get("aliases") if isinstance(item.get("aliases"), list) else []
        target["aliases"] = [str(a) for a in aliases if isinstance(a, str) and a][-MAX_ALIASES:]
        icon = item.get("icon")
        if (isinstance(icon, dict) and isinstance(icon.get("id"), str) and 0 < len(icon["id"]) <= 64
                and isinstance(icon.get("emoji"), str) and is_emoji(icon["emoji"])):
            target["icon"] = {"id": icon["id"], "emoji": icon["emoji"]}
    return config


_config: dict = default_config()


def snapshot() -> dict:
    return copy.deepcopy(_config)


async def load() -> None:
    """Читает настройки из базы. Если базы нет или запись битая — меню по умолчанию."""
    global _config
    from database import db
    try:
        _config = normalize(await db.get_setting(SETTING_KEY))
    except Exception:
        log.exception("Could not load menu buttons, using defaults")
        _config = default_config()


def _text_in(config: dict, key: str, language: str) -> str:
    return config["buttons"][key]["texts"].get(language) or tr(language, key)


def _live_texts(config: dict, key: str) -> set[str]:
    """Подписи, которые клиенты могут прислать сейчас. С премиум-значком Telegram
    присылает текст без смайлика, со старым или запасным меню — с обычным смайликом."""
    result = set()
    for language in LANGUAGES:
        full = _text_in(config, key, language)
        result.add(full)
        if config["buttons"][key]["icon"]:
            result.add(split_emoji(full)[1])
    return result


async def _save(new_config: dict) -> None:
    """Сначала пишем в базу, потом меняем меню — если база недоступна, меню не меняется.
    Подписи, которые пропали из меню, запоминаем: у кого старая клавиатура — кнопка сработает."""
    global _config
    from database import db
    new_config = normalize(new_config)
    for key in BUTTON_KEYS:
        item = new_config["buttons"][key]
        live = _live_texts(new_config, key)
        gone = _live_texts(_config, key) - live - set(all_variants(key))
        aliases = [a for a in item["aliases"] if a not in live]
        aliases += [t for t in sorted(gone) if t not in aliases]
        item["aliases"] = aliases[-MAX_ALIASES:]
    await db.set_setting(SETTING_KEY, new_config)
    _config = new_config


# ------------------------------------------------------------------ чтение

def button(key: str) -> dict:
    return _config["buttons"][key]


def order() -> list[str]:
    return list(_config["order"])


def text(key: str, language: str) -> str:
    """Полный текст кнопки, с обычным смайликом в начале."""
    return _text_in(_config, key, language)


def icon(key: str) -> dict | None:
    return button(key)["icon"]


def icons_failed() -> bool:
    return _config["icons_failed"]


def icons_only() -> bool:
    return _config["icons_only"]


def icon_active(key: str) -> bool:
    return bool(icon(key)) and not icons_failed()


def is_custom_text(key: str, language: str) -> bool:
    return bool(button(key)["texts"].get(language))


def style(key: str) -> str | None:
    return button(key)["style"]


def is_hidden(key: str) -> bool:
    return button(key)["hidden"]


def is_wide(key: str) -> bool:
    wide = button(key)["wide"]
    return key in DEFAULT_WIDE if wide is None else wide


def visible_keys() -> list[str]:
    return [key for key in _config["order"] if not is_hidden(key)]


def layout(language: str) -> list[list[str]]:
    """Ряды меню: «широкая» кнопка занимает строку, остальные идут по две."""
    rows: list[list[str]] = []
    pending: str | None = None
    for key in visible_keys():
        if is_wide(key):
            if pending:
                rows.append([pending])
                pending = None
            rows.append([key])
        elif pending:
            rows.append([pending, key])
            pending = None
        else:
            pending = key
    if pending:
        rows.append([pending])
    return rows


def keyboard_rows(language: str) -> list[list[KeyboardButton]]:
    rows = []
    for row in layout(language):
        buttons = []
        for key in row:
            kwargs = {"style": style(key)} if style(key) else {}
            label = text(key, language)
            if icon_active(key):
                kwargs["icon_custom_emoji_id"] = icon(key)["id"]
                # Telegram рисует значок не всегда и об отказе не сообщает (проверено вживую:
                # клиент получил кнопку без значка). Поэтому обычный смайлик остаётся в тексте,
                # пока админ сам не подтвердит, что видит значок.
                if icons_only():
                    label = split_emoji(label)[1]
            buttons.append(KeyboardButton(text=label, **kwargs))
        rows.append(buttons)
    return rows


def texts_for(key: str) -> set[str]:
    """Все подписи, на которые откликается кнопка: текущие, стандартные и старые."""
    item = button(key)
    result = set(all_variants(key))
    result.update(_live_texts(_config, key))
    result.update(item["aliases"])
    result.update(LEGACY_TEXTS.get(key, []))
    return result


def key_for_text(value: str | None) -> str | None:
    if not value:
        return None
    # Сначала текущие подписи — они важнее старых.
    for key in BUTTON_KEYS:
        if value in _live_texts(_config, key):
            return key
    for key in BUTTON_KEYS:
        if value in texts_for(key):
            return key
    return None


class MenuButton(Filter):
    """Фильтр для обработчиков: «нажата кнопка меню key» — с учётом изменённых подписей."""

    def __init__(self, key: str):
        self.key = key

    async def __call__(self, message: Message) -> bool:
        return key_for_text(message.text) == self.key


# ------------------------------------------------------------------ проверка текста

def _strings(value) -> set[str]:
    if isinstance(value, str):
        return {value}
    if isinstance(value, dict):
        return set().union(*(_strings(v) for v in value.values())) if value else set()
    if isinstance(value, list):
        return set().union(*(_strings(v) for v in value)) if value else set()
    return set()


def _reserved_texts(key: str) -> set[str]:
    """Подписи, которые уже заняты другими кнопками бота (Назад, Главное меню, города…)."""
    reserved: set[str] = set(LANGUAGES.values())
    for strings in TRANSLATIONS.values():
        for name, value in strings.items():
            if name != key and isinstance(value, str):
                reserved.add(value)
    try:
        from keyboards import LOCATIONS
        reserved |= _strings(LOCATIONS)
    except Exception:
        pass
    for other in BUTTON_KEYS:
        if other != key:
            reserved |= texts_for(other)
    return reserved


def clean_text(value: str | None) -> str:
    return " ".join((value or "").split())


def validate_text(key: str, value: str | None, with_icon: bool | None = None) -> str | None:
    """Возвращает причину отказа или None, если текст подходит.
    С премиум-значком проверяем и текст без смайлика — его присылают клиенты."""
    value = clean_text(value)
    if not value:
        return "Текст пустой. Пришлите текст кнопки, например: 📝 Подать объявление"
    if len(value) > MAX_TEXT:
        return f"Слишком длинно: {len(value)} символов. Можно не больше {MAX_TEXT}."
    if value.startswith("/"):
        return "Текст кнопки не может начинаться с «/» — так начинаются команды."
    candidates = {value}
    if icon(key) if with_icon is None else with_icon:
        candidates.add(split_emoji(value)[1])
    if candidates & _reserved_texts(key):
        return "Такой текст уже есть у другой кнопки бота. Придумайте другой, иначе бот перепутает кнопки."
    return None


# ------------------------------------------------------------------ изменения (сразу сохраняются в базу)

def _remember_old(item: dict, old: str | None) -> None:
    if old and old not in item["aliases"]:
        item["aliases"] = (item["aliases"] + [old])[-MAX_ALIASES:]


def _put_text(item: dict, key: str, language: str, value: str) -> None:
    old = item["texts"].get(language)
    if value == tr(language, key):
        item["texts"].pop(language, None)  # совпало со стандартным — храним как стандартный
    else:
        item["texts"][language] = value
    if old != value:
        _remember_old(item, old)  # у кого старая клавиатура — кнопка всё равно сработает
    if value in item["aliases"]:
        item["aliases"].remove(value)


async def set_text(key: str, language: str, value: str) -> None:
    error = validate_text(key, value)
    if error:
        raise ValueError(error)
    config = snapshot()
    _put_text(config["buttons"][key], key, language, clean_text(value))
    await _save(config)


# ------------------------------------------------------------------ смайлик для всех языков

MAX_EMOJI = 16  # флаги и составные смайлики занимают несколько символов


async def set_texts(key: str, texts: dict[str, str], drop_icon: bool = False) -> dict[str, str]:
    """Ставит тексты сразу на нескольких языках одним сохранением (для автоперевода).
    Русский обязателен: если он не подходит — ValueError и ничего не меняется.
    Неподходящие переводы пропускаются (там остаётся прежний текст); возвращает {язык: причина}.
    drop_icon — убрать премиум-значок (админ поставил в текст другой обычный смайлик)."""
    with_icon = False if drop_icon else None
    error = validate_text(key, texts.get("ru"), with_icon=with_icon)
    if error:
        raise ValueError(error)
    config = snapshot()
    item = config["buttons"][key]
    skipped = {}
    for language, value in texts.items():
        if language not in LANGUAGES:
            continue
        error = validate_text(key, value, with_icon=with_icon)
        if error:
            skipped[language] = error
            continue
        _put_text(item, key, language, clean_text(value))
    if drop_icon:
        item["icon"] = None
    await _save(config)
    return skipped


async def reset_texts(key: str) -> None:
    """Стандартные тексты на всех языках, но смайлик, который выбрал админ, остаётся."""
    config = snapshot()
    item = config["buttons"][key]
    for language in LANGUAGES:
        current = split_emoji(text(key, language))[0]
        standard = tr(language, key)
        rest = split_emoji(standard)[1]
        _put_text(item, key, language, clean_text(f"{current} {rest}") if current else standard)
    await _save(config)


def is_emoji(value: str) -> bool:
    """Только смайлики: без букв, цифр и пробелов, и хотя бы один символ-картинка."""
    return (
        bool(value) and len(value) <= MAX_EMOJI
        and not any(ch.isalnum() or ch.isspace() for ch in value)
        and any(unicodedata.category(ch) == "So" for ch in value)
    )


def split_emoji(value: str) -> tuple[str, str]:
    """«📝 Подать объявление» → ("📝", "Подать объявление"); без смайлика → ("", текст)."""
    head, _, rest = value.partition(" ")
    if rest and is_emoji(head):
        return head, rest.strip()
    return "", value


def emoji(key: str, language: str = "ru") -> str:
    return split_emoji(text(key, language))[0]


def validate_emoji(value: str | None) -> str | None:
    value = (value or "").strip()
    if not value:
        return "Пришлите один смайлик, например: 🏠"
    if any(ch.isalnum() or ch.isspace() for ch in value):
        return "Нужен только смайлик — без букв, цифр и пробелов. Например: 🏠"
    if not is_emoji(value):
        return "Это не похоже на смайлик. Пришлите смайлик, например: 🏠"
    return None


async def set_emoji(key: str, value: str | None, custom_emoji_id: str | None = None) -> None:
    """Ставит смайлик в начало кнопки сразу на всех языках (ведущий смайлик заменяется).
    value=None — вернуть исходный смайлик каждого языка (из стандартного текста кнопки).
    custom_emoji_id — премиум-смайлик: на кнопке будет значок, а value — запасной смайлик."""
    if custom_emoji_id is not None and (value is None or not custom_emoji_id.strip() or len(custom_emoji_id) > 64):
        raise ValueError("Не получилось прочитать премиум-смайлик. Пришлите его ещё раз.")
    if value is not None:
        error = validate_emoji(value)
        if error:
            raise ValueError(error)
        value = value.strip()
    config = snapshot()
    item = config["buttons"][key]
    for language in LANGUAGES:
        new_emoji = value if value is not None else split_emoji(tr(language, key))[0]
        rest = split_emoji(text(key, language))[1]
        new_text = clean_text(f"{new_emoji} {rest}")
        error = validate_text(key, new_text, with_icon=custom_emoji_id is not None)
        if error:
            flag = {"ru": "🇷🇺", "uz": "🇺🇿"}.get(language, language)
            raise ValueError(f"{flag} «{new_text}»: {error}")
        _put_text(item, key, language, new_text)
    item["icon"] = {"id": custom_emoji_id, "emoji": value} if custom_emoji_id else None
    if custom_emoji_id:
        config["icons_failed"] = False  # новый премиум-смайлик — пробуем значки снова
        config["icons_only"] = False  # и снова с обычным смайликом, пока админ не увидит значок
    await _save(config)


async def set_icons_only(value: bool) -> None:
    """True — на кнопках только премиум-значок, False — значок и обычный смайлик (надёжно)."""
    config = snapshot()
    config["icons_only"] = bool(value)
    await _save(config)


async def set_style(key: str, value: str | None) -> None:
    if value not in STYLES:
        raise ValueError("Неизвестный цвет")
    config = snapshot()
    config["buttons"][key]["style"] = value
    await _save(config)


async def toggle_hidden(key: str) -> None:
    config = snapshot()
    item = config["buttons"][key]
    if not item["hidden"] and len(visible_keys()) <= 1:
        raise ValueError("Нельзя скрыть последнюю видимую кнопку — меню станет пустым.")
    item["hidden"] = not item["hidden"]
    await _save(config)


async def toggle_wide(key: str) -> None:
    config = snapshot()
    config["buttons"][key]["wide"] = not is_wide(key)
    await _save(config)


async def move(key: str, delta: int) -> None:
    config = snapshot()
    keys = config["order"]
    index = keys.index(key)
    target = max(0, min(len(keys) - 1, index + delta))
    if target == index:
        return
    keys.insert(target, keys.pop(index))
    await _save(config)


async def reset(key: str) -> None:
    config = snapshot()
    item = config["buttons"][key]
    aliases = list(item["aliases"])
    for old in item["texts"].values():
        if old not in aliases:
            aliases.append(old)
    config["buttons"][key] = {**_default_button(), "aliases": aliases[-MAX_ALIASES:]}
    order_default = BUTTON_KEYS.index(key)
    config["order"].remove(key)
    config["order"].insert(min(order_default, len(config["order"])), key)
    await _save(config)


async def reset_all() -> None:
    config = default_config()
    for key in BUTTON_KEYS:
        item = button(key)
        aliases = list(item["aliases"]) + [t for t in item["texts"].values() if t not in item["aliases"]]
        config["buttons"][key]["aliases"] = aliases[-MAX_ALIASES:]
    await _save(config)


# ------------------------------------------------------------------ если Telegram не принял премиум-значок

def plain_markup(markup: ReplyKeyboardMarkup) -> ReplyKeyboardMarkup:
    """Та же клавиатура, но вместо премиум-значков — обычные смайлики в тексте."""
    fallback = {item["icon"]["id"]: item["icon"]["emoji"] for item in _config["buttons"].values() if item["icon"]}
    rows = []
    for row in markup.keyboard:
        new_row = []
        for btn in row:
            if btn.icon_custom_emoji_id:
                emoji_char = fallback.get(btn.icon_custom_emoji_id)
                has_emoji = bool(split_emoji(btn.text)[0])  # смайлик уже в тексте — второй не нужен
                label = f"{emoji_char} {btn.text}" if emoji_char and not has_emoji else btn.text
                btn = btn.model_copy(update={"text": label, "icon_custom_emoji_id": None})
            new_row.append(btn)
        rows.append(new_row)
    return markup.model_copy(update={"keyboard": rows})


def _has_icons(markup) -> bool:
    return isinstance(markup, ReplyKeyboardMarkup) and any(
        btn.icon_custom_emoji_id for row in markup.keyboard for btn in row
    )


ICONS_FAILED_NOTICE = (
    "⚠️ Telegram не принял премиум-смайлик на кнопках меню. Такие значки работают, "
    "только если у владельца бота есть Telegram Premium.\n"
    "Сейчас клиенты видят на кнопках обычный смайлик — меню работает как прежде.\n"
    "Попробовать снова: /buttons → кнопка → «😀 Смайлик для всех языков» → премиум-смайлик."
)


class IconFallbackMiddleware:
    """Middleware сессии бота: если Telegram отклонил сообщение с премиум-значками на кнопках,
    отправляет его ещё раз с обычными смайликами, выключает значки и один раз пишет админу."""

    def __init__(self, owner_id: int):
        self.owner_id = owner_id

    async def __call__(self, make_request, bot, method):
        markup = getattr(method, "reply_markup", None)
        if not _has_icons(markup):
            return await make_request(bot, method)
        try:
            return await make_request(bot, method)
        except TelegramBadRequest as error:
            log.warning("Telegram rejected premium emoji on menu buttons: %s", error.message)
            result = await make_request(bot, method.model_copy(update={"reply_markup": plain_markup(markup)}))
        # Без значков получилось — значит, дело было в них.
        if not icons_failed():
            try:
                config = snapshot()
                config["icons_failed"] = True
                await _save(config)
            except Exception:
                _config["icons_failed"] = True  # хотя бы до перезапуска
                log.exception("Could not save icons_failed")
            try:
                await make_request(bot, SendMessage(chat_id=self.owner_id, text=ICONS_FAILED_NOTICE))
            except Exception:
                log.exception("Could not notify admin about premium emoji")
        return result
