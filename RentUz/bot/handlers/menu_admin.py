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
from config import OWNER_CHAT_ID
from keyboards import main_menu_keyboard
from security import admin_denied
from .states import MenuButtonsForm

router = Router()


def escape(value: str) -> str:
    return _escape(value, quote=False)  # для parse_mode=HTML кавычки экранировать не нужно


LANG_NAMES = {"ru": "🇷🇺 русском", "uz": "🇺🇿 узбекском"}
LANG_FLAGS = {"ru": "🇷🇺", "uz": "🇺🇿"}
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
    if menu_buttons.icon(key) and menu_buttons.icons_failed():
        lines.insert(-2, "⚠️ Telegram не принял премиум-значок (нужен Telegram Premium у владельца бота), "
                         "поэтому клиенты видят обычный смайлик.")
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
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✏️ Текст 🇷🇺", callback_data=cb("text", "ru")),
         InlineKeyboardButton(text="✏️ Текст 🇺🇿", callback_data=cb("text", "uz"))],
        [InlineKeyboardButton(text="😀 Смайлик для всех языков", callback_data=cb("emoji"))],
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
    if await state.get_state() in (MenuButtonsForm.text.state, MenuButtonsForm.emoji.state):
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
        ("\nНа кнопке будет премиум-значок. Если у владельца бота нет Telegram Premium, "
         "Telegram покажет обычный смайлик — бот предупредит." if menu_buttons.icon(key) else "") +
        "\n" + "\n".join(f"{flag} {escape(menu_buttons.text(key, language))}" for language, flag in LANG_FLAGS.items()) +
        "\nНиже — ваше обновлённое меню.",
        reply_markup=main_menu_keyboard("ru"),
        parse_mode="HTML",
    )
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
