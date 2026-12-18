"""Админ-панель кнопок главного меню: команда /buttons (только для администратора).

Администратор прямо в боте меняет у каждой кнопки меню текст со смайликом
(отдельно на русском и узбекском), цвет, место, ширину и видимость.
Всё сохраняется в базу (menu_buttons.py) и переживает перезапуск бота.
Роутер подключается сразу после admin.router — раньше анкет и меню, чтобы
новый текст кнопки не перехватили другие обработчики."""
from __future__ import annotations

from html import escape as _escape

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.filters.callback_data import CallbackData
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

import menu_buttons
import menu_translate
from config import OWNER_CHAT_ID
from keyboards import main_menu_keyboard
from security import admin_denied
from .states import MenuButtonsForm

router = Router()


def escape(value: str) -> str:
    return _escape(value, quote=False)  # для parse_mode=HTML кавычки экранировать не нужно


LANG_NAMES = {"ru": "🇷🇺 русском", "uz": "🇺🇿 узбекском"}
LANG_FLAGS = {"ru": "🇷🇺", "uz": "🇺🇿"}
LANG_TITLES = {"ru": "🇷🇺 русский", "uz": "🇺🇿 узбекский"}
TRANSLATE_OFF = ("🌐 Автоперевод пока выключен: в настройках бота на Render нет ключа GEMINI_API_KEY.\n"
                 "Когда ключ добавят, кнопка заработает сама. А пока тексты можно поменять вручную "
                 "кнопками «✏️ Текст 🇷🇺» и «✏️ Текст 🇺🇿».")
STYLE_CODES = {"primary": "primary", "success": "success", "danger": "danger", "none": None}
COLOR_NOTE = ("<i>Цвета видны в Telegram, обновлённом после февраля 2026. "
              "В старых версиях Telegram кнопки обычные, но работают так же.</i>")


class MenuEdit(CallbackData, prefix="mb"):
    action: str
    key: str = ""
    value: str = ""


def _is_owner(event) -> bool:
    return bool(event.from_user) and event.from_user.id == OWNER_CHAT_ID


# ------------------------------------------------------------------ экраны

def _style_mark(key: str) -> str:
    return menu_buttons.STYLES[menu_buttons.style(key)].split()[0]


def _preview_lines(language: str) -> list[str]:
    lines = []
    for row in menu_buttons.layout(language):
        lines.append("  ".join(f"[{escape(menu_buttons.text(key, language))}]" for key in row))
    return lines


def panel_text() -> str:
    hidden = [menu_buttons.TITLES[k] for k in menu_buttons.order() if menu_buttons.is_hidden(k)]
    text = (
        "🎛 <b>Кнопки главного меню</b>\n\n"
        "Так меню видят клиенты (🇷🇺):\n" + "\n".join(_preview_lines("ru")) + "\n\n"
    )
    if hidden:
        text += "🙈 Скрыты: " + ", ".join(escape(t) for t in hidden) + "\n\n"
    text += "Нажмите на кнопку ниже, чтобы поменять её текст, цвет, место или скрыть её.\n\n" + COLOR_NOTE
    return text


def panel_keyboard() -> InlineKeyboardMarkup:
    rows = []
    for key in menu_buttons.order():
        label = f"{_style_mark(key)} {menu_buttons.text(key, 'ru')}"
        if menu_buttons.is_hidden(key):
            label = f"🙈 {label}"
        rows.append([InlineKeyboardButton(text=label, callback_data=MenuEdit(action="open", key=key).pack())])
    rows.append([
        InlineKeyboardButton(text="👀 Моё меню 🇷🇺", callback_data=MenuEdit(action="show", value="ru").pack()),
        InlineKeyboardButton(text="👀 Моё меню 🇺🇿", callback_data=MenuEdit(action="show", value="uz").pack()),
    ])
    rows.append([InlineKeyboardButton(text="↩️ Вернуть всё как было", callback_data=MenuEdit(action="reset_all").pack())])
    rows.append([InlineKeyboardButton(text="✖️ Закрыть", callback_data=MenuEdit(action="close").pack())])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def icon_note(key: str) -> str:
    """Честно объясняем админу, что увидят клиенты на кнопке с премиум-смайликом."""
    item = menu_buttons.icon(key)
    if not item:
        return ""
    plain = escape(item["emoji"])
    if menu_buttons.icons_failed():
        return (f"⚠️ Telegram не принял премиум-значок (нужен Telegram Premium у владельца бота), "
                f"поэтому клиенты видят обычный смайлик {plain}.")
    if menu_buttons.icons_only():
        return ("✨ Сейчас на кнопках только премиум-значок, без обычного смайлика (вы подтвердили, "
                "что видите значок). Если значок пропал — нажмите «😀 Показывать и обычный смайлик».")
    return (f"ℹ️ Что видят клиенты: премиум-значок ✨ и рядом обычный смайлик {plain} — "
            f"или только {plain}, если Telegram не нарисует значок. Telegram рисует такие значки "
            "только когда у владельца бота есть Telegram Premium, и не сообщает боту, если не нарисовал. "
            "Поэтому обычный смайлик остаётся на кнопке, и она никогда не останется без смайлика.\n"
            "Если в «👀 Моё меню» вы видите премиум-значок — можно убрать обычный смайлик кнопкой ниже.")


def card_text(key: str) -> str:
    position = menu_buttons.order().index(key) + 1
    total = len(menu_buttons.order())
    lines = [f"🔘 <b>{escape(menu_buttons.TITLES[key])}</b>\n"]
    for language, flag in LANG_FLAGS.items():
        mark = "" if menu_buttons.is_custom_text(key, language) else " <i>(стандартный)</i>"
        lines.append(f"{flag} Текст: {escape(menu_buttons.text(key, language))}{mark}")
    emojis = " / ".join(menu_buttons.emoji(key, language) or "—" for language in LANG_FLAGS)
    lines += [
        f"😀 Смайлик (🇷🇺 / 🇺🇿): {emojis}" + (" — премиум ✨" if menu_buttons.icon(key) else ""),
        f"🎨 Цвет: {menu_buttons.STYLES[menu_buttons.style(key)]}",
        "👁 Видна в меню" if not menu_buttons.is_hidden(key) else "🙈 Скрыта — клиенты её не видят",
        "↔️ Ширина: во всю строку" if menu_buttons.is_wide(key) else "↔️ Ширина: половина строки (по две в ряд)",
        f"📍 Место: {position} из {total}",
        "",
        COLOR_NOTE,
    ]
    if menu_buttons.icon(key):
        lines.insert(-2, icon_note(key))
    return "\n".join(lines)


def card_keyboard(key: str) -> InlineKeyboardMarkup:
    def cb(action: str, value: str = "") -> str:
        return MenuEdit(action=action, key=key, value=value).pack()

    current = menu_buttons.style(key)
    colors = []
    for code, style in STYLE_CODES.items():
        label = menu_buttons.STYLES[style]
        if style == current:
            label = "✅ " + label.split(" ", 1)[1]
        kwargs = {"style": style} if style else {}
        colors.append(InlineKeyboardButton(text=label, callback_data=cb("style", code), **kwargs))
    hidden = menu_buttons.is_hidden(key)
    icon_rows = []
    if menu_buttons.icon(key) and not menu_buttons.icons_failed():
        if menu_buttons.icons_only():
            icon_rows.append([InlineKeyboardButton(text="😀 Показывать и обычный смайлик",
                                                   callback_data=cb("icons_only", "0"))])
        else:
            icon_rows.append([InlineKeyboardButton(text="✨ Вижу значок — убрать обычный смайлик",
                                                   callback_data=cb("icons_only", "1"))])
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✏️ Текст 🇷🇺", callback_data=cb("text", "ru")),
         InlineKeyboardButton(text="✏️ Текст 🇺🇿", callback_data=cb("text", "uz"))],
        [InlineKeyboardButton(text="🌐 Текст на всех языках (автоперевод)", callback_data=cb("translate"))],
        [InlineKeyboardButton(text="😀 Смайлик для всех языков", callback_data=cb("emoji"))],
        *icon_rows,
        colors[:2],
        colors[2:],
        [InlineKeyboardButton(text="⬆️ Выше", callback_data=cb("up")),
         InlineKeyboardButton(text="⬇️ Ниже", callback_data=cb("down"))],
        [InlineKeyboardButton(text="👁 Показать" if hidden else "🙈 Скрыть", callback_data=cb("hide")),
         InlineKeyboardButton(text="↔️ Ширина", callback_data=cb("wide"))],
        [InlineKeyboardButton(text="↩️ Вернуть эту кнопку как было", callback_data=cb("reset"))],
        [InlineKeyboardButton(text="◀️ Ко всем кнопкам", callback_data=MenuEdit(action="list").pack())],
    ])


async def _edit(callback: CallbackQuery, text: str, markup: InlineKeyboardMarkup) -> None:
    try:
        await callback.message.edit_text(text, reply_markup=markup, parse_mode="HTML")
    except Exception:  # сообщение не изменилось или слишком старое — шлём новое
        await callback.message.answer(text, reply_markup=markup, parse_mode="HTML")


# ------------------------------------------------------------------ команда

@router.message(Command("buttons"), F.func(_is_owner))
async def buttons_command(message: Message, state: FSMContext):
    """/buttons — открыть панель кнопок меню."""
    if await state.get_state() in (MenuButtonsForm.text.state, MenuButtonsForm.emoji.state,
                                   MenuButtonsForm.translate.state):
        await state.set_state(None)
    await message.answer(panel_text(), reply_markup=panel_keyboard(), parse_mode="HTML")


# ------------------------------------------------------------------ ввод нового текста

def _not_command(message: Message) -> bool:
    """Команды (/start, /stats…) не считаем новым текстом — они работают как обычно."""
    value = (message.text or "").strip()
    return not value.startswith("/") or value.lower().startswith("/cancel")


@router.message(MenuButtonsForm.text, F.func(_is_owner), F.func(_not_command))
async def new_text_received(message: Message, state: FSMContext):
    data = await state.get_data()
    key, language = data.get("mb_key"), data.get("mb_lang")
    typed = (message.text or "").strip().lower()
    if typed.startswith("/cancel") or typed in ("отмена", "❌ отмена") or key not in menu_buttons.TITLES:
        await state.set_state(None)
        await message.answer("Хорошо, текст не меняю.")
        if key in menu_buttons.TITLES:
            await message.answer(card_text(key), reply_markup=card_keyboard(key), parse_mode="HTML")
        return
    if not message.text:
        await message.answer("Пришлите текст сообщением (смайлик можно поставить в начало). Отмена — /cancel")
        return
    try:
        await menu_buttons.set_text(key, language, message.text)
    except ValueError as error:
        await message.answer(f"⚠️ {error}\n\nПришлите другой текст или /cancel для отмены.")
        return
    except Exception:
        await message.answer("⚠️ Не получилось сохранить: база данных не ответила. Попробуйте ещё раз через минуту.")
        return
    await state.set_state(None)
    await message.answer(
        f"✅ Сохранено. Новый текст на {LANG_NAMES[language]}: {escape(menu_buttons.text(key, language))}\n"
        "Ниже — ваше обновлённое меню.",
        reply_markup=main_menu_keyboard(language),
        parse_mode="HTML",
    )
    await message.answer(card_text(key), reply_markup=card_keyboard(key), parse_mode="HTML")


# ------------------------------------------------------------------ ввод смайлика для всех языков

@router.message(MenuButtonsForm.emoji, F.func(_is_owner), F.func(_not_command))
async def new_emoji_received(message: Message, state: FSMContext):
    key = (await state.get_data()).get("mb_key")
    typed = (message.text or "").strip()
    if typed.lower().startswith("/cancel") or typed.lower() in ("отмена", "❌ отмена") or key not in menu_buttons.TITLES:
        await state.set_state(None)
        await message.answer("Хорошо, смайлик не меняю.")
        if key in menu_buttons.TITLES:
            await message.answer(card_text(key), reply_markup=card_keyboard(key), parse_mode="HTML")
        return
    if not typed:
        await message.answer("Пришлите смайлик сообщением, например: 🏠\n«-» — вернуть исходный. Отмена — /cancel")
        return
    try:
        custom = [e for e in (message.entities or []) if e.type == "custom_emoji" and e.custom_emoji_id]
        if len(custom) > 1:
            raise ValueError("Пришлите один премиум-смайлик, а не несколько.")
        custom_id = custom[0].custom_emoji_id if custom and typed != "-" else None
        await menu_buttons.set_emoji(key, None if typed == "-" else typed, custom_emoji_id=custom_id)
    except ValueError as error:
        await message.answer(f"⚠️ {error}\n\nПришлите другой смайлик, «-» чтобы вернуть исходный, или /cancel.")
        return
    except Exception:
        await message.answer("⚠️ Не получилось сохранить: база данных не ответила. Попробуйте ещё раз через минуту.")
        return
    await state.set_state(None)
    await message.answer(
        ("✅ Вернул исходный смайлик." if typed == "-" else
         f"✅ {'Премиум-смайлик' if menu_buttons.icon(key) else 'Смайлик'} {escape(typed)} поставлен на всех языках.") +
        ("\n\n" + icon_note(key) + "\n" if menu_buttons.icon(key) else "") +
        "\n" + "\n".join(f"{flag} {escape(menu_buttons.text(key, language))}" for language, flag in LANG_FLAGS.items()) +
        "\nНиже — ваше обновлённое меню.",
        reply_markup=main_menu_keyboard("ru"),
        parse_mode="HTML",
    )
    await message.answer(card_text(key), reply_markup=card_keyboard(key), parse_mode="HTML")


# ------------------------------------------------------------------ текст на всех языках (автоперевод)

def _texts_lines(key: str) -> str:
    return "\n".join(f"{flag} {escape(menu_buttons.text(key, language))}" for language, flag in LANG_FLAGS.items())


@router.message(MenuButtonsForm.translate, F.func(_is_owner), F.func(_not_command))
async def translate_text_received(message: Message, state: FSMContext):
    key = (await state.get_data()).get("mb_key")
    typed = (message.text or "").strip()
    if typed.lower().startswith("/cancel") or typed.lower() in ("отмена", "❌ отмена") or key not in menu_buttons.TITLES:
        await state.set_state(None)
        await message.answer("Хорошо, текст не меняю.")
        if key in menu_buttons.TITLES:
            await message.answer(card_text(key), reply_markup=card_keyboard(key), parse_mode="HTML")
        return
    if not typed:
        await message.answer("Пришлите текст кнопки на русском сообщением. «-» — вернуть стандартные тексты. "
                             "Отмена — /cancel")
        return

    if typed == "-":
        try:
            await menu_buttons.reset_texts(key)
        except Exception:
            await message.answer("⚠️ Не получилось сохранить: база данных не ответила. Попробуйте ещё раз через минуту.")
            return
        await state.set_state(None)
        await message.answer("✅ Вернул стандартные тексты на всех языках (смайлик оставил):\n" + _texts_lines(key) +
                             "\nНиже — ваше обновлённое меню.", reply_markup=main_menu_keyboard("ru"), parse_mode="HTML")
        await message.answer(card_text(key), reply_markup=card_keyboard(key), parse_mode="HTML")
        return

    if not menu_translate.is_configured():
        await state.set_state(None)
        await message.answer(TRANSLATE_OFF)
        await message.answer(card_text(key), reply_markup=card_keyboard(key), parse_mode="HTML")
        return

    head, rest = menu_buttons.split_emoji(menu_buttons.clean_text(typed))
    if not rest or menu_buttons.is_emoji(rest):
        await message.answer("Пришлите текст кнопки словами, например: <code>🏠 Сдать квартиру</code>. "
                             "Отмена — /cancel", parse_mode="HTML")
        return
    icon = menu_buttons.icon(key)
    drop_icon = bool(head and icon and head != icon["emoji"])  # новый обычный смайлик вместо премиум
    with_icon = False if drop_icon else None

    def with_emoji(language: str, value: str) -> str:
        lead = head or menu_buttons.emoji(key, language)  # смайлик сохраняем
        return menu_buttons.clean_text(f"{lead} {value}") if lead else value

    ru_text = with_emoji("ru", rest)
    error = menu_buttons.validate_text(key, ru_text, with_icon=with_icon)
    if error:
        await message.answer(f"⚠️ {error}\n\nПришлите другой текст или /cancel для отмены.")
        return

    others = [language for language in LANG_FLAGS if language != "ru"]
    await message.answer("⏳ Перевожу на другие языки, это может занять до минуты…")
    try:
        translated = await menu_translate.translate(rest, others, limit=menu_buttons.MAX_TEXT - 3)
    except menu_translate.TranslateUnavailable:
        await state.set_state(None)
        await message.answer(TRANSLATE_OFF)
        await message.answer(card_text(key), reply_markup=card_keyboard(key), parse_mode="HTML")
        return
    except Exception:
        translated = {}

    texts = {"ru": ru_text}
    failed = {}
    for language in others:
        value = translated.get(language)
        if not value:
            failed[language] = "нейросеть не ответила"
            continue
        texts[language] = with_emoji(language, menu_buttons.split_emoji(value)[1])
    try:
        skipped = await menu_buttons.set_texts(key, texts, drop_icon=drop_icon)
    except ValueError as error:
        await message.answer(f"⚠️ {error}\n\nПришлите другой текст или /cancel для отмены.")
        return
    except Exception:
        await message.answer("⚠️ Не получилось сохранить: база данных не ответила. Попробуйте ещё раз через минуту.")
        return
    for language, reason in skipped.items():
        failed[language] = f"перевод «{escape(texts[language])}» не подошёл: {reason[:1].lower()}{reason[1:]}"
    await state.set_state(None)

    reply = "✅ Сохранено:\n" + _texts_lines(key)
    if failed:
        reply += "\n\n⚠️ Не удалось перевести: " + "; ".join(
            f"{LANG_TITLES[language]} — {reason}" for language, reason in failed.items())
        reply += ("\nТам остался прежний текст. Его можно поменять вручную кнопкой "
                  + ", ".join(f"«✏️ Текст {LANG_FLAGS[language]}»" for language in failed) + ".")
    if drop_icon:
        reply += "\n\nПремиум-смайлик убран: вы поставили в текст другой смайлик."
    reply += "\nНиже — ваше обновлённое меню."
    await message.answer(reply, reply_markup=main_menu_keyboard("ru"), parse_mode="HTML")
    await message.answer(card_text(key), reply_markup=card_keyboard(key), parse_mode="HTML")


# ------------------------------------------------------------------ кнопки панели

@router.callback_query(MenuEdit.filter(), ~F.func(_is_owner))
async def not_owner_callback(callback: CallbackQuery):
    admin_denied(callback.from_user.id, "menu buttons")
    await callback.answer("⛔ Только для администратора", show_alert=True)


@router.callback_query(MenuEdit.filter(F.action == "list"))
async def show_list(callback: CallbackQuery, state: FSMContext):
    await _edit(callback, panel_text(), panel_keyboard())
    await callback.answer()


@router.callback_query(MenuEdit.filter(F.action == "close"))
async def close_panel(callback: CallbackQuery):
    try:
        await callback.message.delete()
    except Exception:
        pass
    await callback.answer("Панель закрыта. Открыть снова: /buttons")


@router.callback_query(MenuEdit.filter(F.action == "show"))
async def show_menu(callback: CallbackQuery, callback_data: MenuEdit):
    language = callback_data.value if callback_data.value in LANG_FLAGS else "ru"
    await callback.message.answer(
        f"👀 Так сейчас выглядит меню на {LANG_NAMES[language]} — оно у вас под полем ввода.",
        reply_markup=main_menu_keyboard(language),
    )
    await callback.answer()


@router.callback_query(MenuEdit.filter(F.action == "reset_all"))
async def ask_reset_all(callback: CallbackQuery):
    await _edit(
        callback,
        "↩️ Вернуть все кнопки меню как было изначально?\n"
        "Тексты, цвета, порядок и скрытие сбросятся. Старые подписи продолжат работать.",
        InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="Да, вернуть", callback_data=MenuEdit(action="reset_all_yes").pack()),
            InlineKeyboardButton(text="Нет", callback_data=MenuEdit(action="list").pack()),
        ]]),
    )
    await callback.answer()


@router.callback_query(MenuEdit.filter(F.action == "reset_all_yes"))
async def do_reset_all(callback: CallbackQuery):
    try:
        await menu_buttons.reset_all()
    except Exception:
        await callback.answer("⚠️ База данных не ответила, попробуйте ещё раз", show_alert=True)
        return
    await _edit(callback, panel_text(), panel_keyboard())
    await callback.answer("Меню вернулось к изначальному виду")


@router.callback_query(MenuEdit.filter(F.action == "text"))
async def ask_text(callback: CallbackQuery, callback_data: MenuEdit, state: FSMContext):
    key, language = callback_data.key, callback_data.value
    if key not in menu_buttons.TITLES or language not in LANG_FLAGS:
        await callback.answer()
        return
    await state.set_state(MenuButtonsForm.text)
    await state.update_data(mb_key=key, mb_lang=language)
    await callback.message.answer(
        f"✏️ Пришлите новый текст кнопки «{escape(menu_buttons.TITLES[key])}» на {LANG_NAMES[language]}.\n"
        f"Сейчас: <code>{escape(menu_buttons.text(key, language))}</code>\n\n"
        f"Смайлик ставьте прямо в текст, например: <code>🏠 Сдать квартиру</code>\n"
        f"Не длиннее {menu_buttons.MAX_TEXT} символов. Отмена — /cancel",
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(MenuEdit.filter(F.action == "translate"))
async def ask_translate(callback: CallbackQuery, callback_data: MenuEdit, state: FSMContext):
    key = callback_data.key
    if key not in menu_buttons.TITLES:
        await callback.answer()
        return
    if not menu_translate.is_configured():
        await callback.message.answer(TRANSLATE_OFF)
        await callback.answer()
        return
    await state.set_state(MenuButtonsForm.translate)
    await state.update_data(mb_key=key)
    await callback.message.answer(
        f"🌐 Пришлите новый текст кнопки «{escape(menu_buttons.TITLES[key])}» на русском.\n"
        "Бот сам переведёт его на узбекский. Смайлик в начале останется на всех языках "
        "(если не пришлёте смайлик — останется нынешний).\n\n"
        f"Сейчас:\n{_texts_lines(key)}\n\n"
        f"Не длиннее {menu_buttons.MAX_TEXT} символов. «-» — вернуть стандартные тексты на всех языках. "
        "Отмена — /cancel",
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(MenuEdit.filter(F.action == "emoji"))
async def ask_emoji(callback: CallbackQuery, callback_data: MenuEdit, state: FSMContext):
    key = callback_data.key
    if key not in menu_buttons.TITLES:
        await callback.answer()
        return
    await state.set_state(MenuButtonsForm.emoji)
    await state.update_data(mb_key=key)
    current = "\n".join(f"{flag} <code>{escape(menu_buttons.text(key, language))}</code>"
                         for language, flag in LANG_FLAGS.items())
    await callback.message.answer(
        f"😀 Пришлите один смайлик для кнопки «{escape(menu_buttons.TITLES[key])}».\n"
        "Он встанет в начало кнопки сразу в русском и узбекском меню, старый смайлик заменится.\n\n"
        f"Сейчас:\n{current}\n\n"
        "Можно прислать и премиум-смайлик ✨ — он встанет на кнопку значком.\n"
        "«-» — вернуть исходный смайлик. Отмена — /cancel",
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(MenuEdit.filter())
async def button_action(callback: CallbackQuery, callback_data: MenuEdit):
    """open / style / up / down / hide / wide / reset — меняем и показываем карточку заново."""
    key, action = callback_data.key, callback_data.action
    if key not in menu_buttons.TITLES:
        await callback.answer("Эта кнопка больше не существует")
        return
    notice = None
    try:
        if action == "style":
            if callback_data.value not in STYLE_CODES:
                await callback.answer()
                return
            await menu_buttons.set_style(key, STYLE_CODES[callback_data.value])
            notice = f"Цвет: {menu_buttons.STYLES[menu_buttons.style(key)]}"
        elif action in ("up", "down"):
            await menu_buttons.move(key, -1 if action == "up" else 1)
        elif action == "hide":
            await menu_buttons.toggle_hidden(key)
            notice = "Кнопка скрыта" if menu_buttons.is_hidden(key) else "Кнопка снова видна"
        elif action == "wide":
            await menu_buttons.toggle_wide(key)
        elif action == "icons_only":
            await menu_buttons.set_icons_only(callback_data.value == "1")
            notice = ("На кнопках только премиум-значок" if menu_buttons.icons_only()
                      else "На кнопках снова и обычный смайлик")
            await callback.message.answer(
                "👀 Обновлённое меню — оно у вас под полем ввода. Если смайлик пропал, "
                "нажмите «😀 Показывать и обычный смайлик».",
                reply_markup=main_menu_keyboard("ru"),
            )
        elif action == "reset":
            await menu_buttons.reset(key)
            notice = "Кнопка вернулась к изначальному виду"
        elif action != "open":
            await callback.answer()
            return
    except ValueError as error:
        await callback.answer(str(error), show_alert=True)
        return
    except Exception:
        await callback.answer("⚠️ База данных не ответила, попробуйте ещё раз", show_alert=True)
        return
    await _edit(callback, card_text(key), card_keyboard(key))
    await callback.answer(notice or None)
