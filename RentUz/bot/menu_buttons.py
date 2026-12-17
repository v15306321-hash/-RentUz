"""Настройки кнопок главного меню (обычная клавиатура под полем ввода).

Администратор меняет их прямо в боте командой /buttons: текст (со смайликом)
на русском и узбекском, цвет, место в меню, ширину и видимость.
Настройки лежат в базе (таблица bot_settings), поэтому переживают перезапуск.

Цвет — поле style у KeyboardButton (Bot API 9.4): синий primary, зелёный success,
красный danger. В Telegram, обновлённом после февраля 2026, кнопки цветные,
в старых версиях — обычные."""
from __future__ import annotations

import copy
import logging
import unicodedata

from aiogram.filters import Filter
from aiogram.types import KeyboardButton, Message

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
    return {"texts": {}, "style": None, "hidden": False, "wide": None, "aliases": []}


def default_config() -> dict:
    return {"order": list(BUTTON_KEYS), "buttons": {key: _default_button() for key in BUTTON_KEYS}}


def normalize(raw) -> dict:
    """Приводит сохранённые настройки к правильному виду; мусор отбрасывает."""
    config = default_config()
    if not isinstance(raw, dict):
        return config
    order = [key for key in raw.get("order") or [] if key in BUTTON_KEYS]
    order = list(dict.fromkeys(order))
    order += [key for key in BUTTON_KEYS if key not in order]
    config["order"] = order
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


async def _save(new_config: dict) -> None:
    """Сначала пишем в базу, потом меняем меню — если база недоступна, меню не меняется."""
    global _config
    from database import db
    new_config = normalize(new_config)
    await db.set_setting(SETTING_KEY, new_config)
    _config = new_config


# ------------------------------------------------------------------ чтение

def button(key: str) -> dict:
    return _config["buttons"][key]


def order() -> list[str]:
    return list(_config["order"])


def text(key: str, language: str) -> str:
    return button(key)["texts"].get(language) or tr(language, key)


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
            buttons.append(KeyboardButton(text=text(key, language), **kwargs))
        rows.append(buttons)
    return rows


def texts_for(key: str) -> set[str]:
    """Все подписи, на которые откликается кнопка: текущие, стандартные и старые."""
    item = button(key)
    result = set(all_variants(key))
    result.update(item["texts"].values())
    result.update(item["aliases"])
    result.update(LEGACY_TEXTS.get(key, []))
    return result


def key_for_text(value: str | None) -> str | None:
    if not value:
        return None
    # Сначала текущие подписи — они важнее старых.
    for key in BUTTON_KEYS:
        if value in button(key)["texts"].values():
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


def validate_text(key: str, value: str | None) -> str | None:
    """Возвращает причину отказа или None, если текст подходит."""
    value = clean_text(value)
    if not value:
        return "Текст пустой. Пришлите текст кнопки, например: 📝 Подать объявление"
    if len(value) > MAX_TEXT:
        return f"Слишком длинно: {len(value)} символов. Можно не больше {MAX_TEXT}."
    if value.startswith("/"):
        return "Текст кнопки не может начинаться с «/» — так начинаются команды."
    if value in _reserved_texts(key):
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


async def set_emoji(key: str, value: str | None) -> None:
    """Ставит смайлик в начало кнопки сразу на всех языках (ведущий смайлик заменяется).
    value=None — вернуть исходный смайлик каждого языка (из стандартного текста кнопки)."""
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
        error = validate_text(key, new_text)
        if error:
            flag = {"ru": "🇷🇺", "uz": "🇺🇿"}.get(language, language)
            raise ValueError(f"{flag} «{new_text}»: {error}")
        _put_text(item, key, language, new_text)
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
