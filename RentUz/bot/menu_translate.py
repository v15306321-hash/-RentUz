"""Автоперевод текста кнопки меню через нейросеть Gemini.

Ключ берётся из переменной окружения GEMINI_API_KEY (её добавляют в настройках
сервиса на Render). Если ключа нет, перевод просто недоступен — бот работает как раньше.
Запрос идёт через OpenAI-совместимый адрес Gemini, как в боте Auto-Repled:
пробуем модели flash по очереди, на всё не больше 60 секунд, ответ — JSON {язык: текст}."""
from __future__ import annotations

import asyncio
import json
import logging
import os
import re

log = logging.getLogger(__name__)

GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
DEFAULT_MODELS = "gemini-3.8-flash,gemini-3.7-flash,gemini-3.6-flash,gemini-3.5-flash,gemini-3.5-flash-lite"
TIMEOUT = 60  # секунд на весь перевод
LANGUAGE_NAMES = {"ru": "Russian", "uz": "Uzbek (Latin script, as used in Uzbekistan)"}

PROMPT = (
    "You translate short Telegram bot menu button labels for a real-estate rental bot in Uzbekistan. "
    "Translate the Russian label into these languages: {targets}. "
    "Keep it short (at most {limit} characters), natural, in the same style; keep numbers, "
    "percent signs and symbols. Do not add emoji, quotes or explanations. "
    'Answer with JSON only, like {example}.'
)


class TranslateUnavailable(Exception):
    """Нет ключа GEMINI_API_KEY — автоперевод выключен."""


def is_configured() -> bool:
    return bool(os.getenv("GEMINI_API_KEY", "").strip())


def models() -> list[str]:
    raw = os.getenv("GEMINI_MODELS") or DEFAULT_MODELS
    return [m.strip() for m in raw.split(",") if m.strip()]


_client = None
_client_key = None


def _get_client():
    global _client, _client_key
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if not key:
        raise TranslateUnavailable()
    if _client is None or _client_key != key:
        from openai import AsyncOpenAI
        _client = AsyncOpenAI(api_key=key, base_url=GEMINI_BASE_URL, max_retries=1, timeout=TIMEOUT)
        _client_key = key
    return _client


def parse_answer(answer: str | None, languages: list[str]) -> dict[str, str]:
    """Достаёт {язык: текст} из ответа модели; лишнее и пустое отбрасывает."""
    if not answer:
        return {}
    match = re.search(r"\{.*\}", answer, re.S)  # модель могла обернуть JSON в ```json … ```
    if not match:
        return {}
    try:
        data = json.loads(match.group(0))
    except ValueError:
        return {}
    if not isinstance(data, dict):
        return {}
    result = {}
    for language in languages:
        value = data.get(language)
        if isinstance(value, str) and value.strip():
            result[language] = " ".join(value.split())
    return result


async def _ask(client, model: str, text: str, languages: list[str], limit: int) -> str | None:
    targets = ", ".join(f'"{lang}" = {LANGUAGE_NAMES.get(lang, lang)}' for lang in languages)
    example = json.dumps({lang: "..." for lang in languages})
    resp = await client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": PROMPT.format(targets=targets, limit=limit, example=example)},
            {"role": "user", "content": text},
        ],
        response_format={"type": "json_object"},
        max_tokens=400,
    )
    return resp.choices[0].message.content if resp.choices else None


async def _translate(text: str, languages: list[str], limit: int) -> dict[str, str]:
    client = _get_client()
    best: dict[str, str] = {}
    for model in models():
        try:
            got = parse_answer(await _ask(client, model, text, languages, limit), languages)
        except asyncio.CancelledError:
            raise
        except Exception as error:  # модели нет, перегружена, сеть — пробуем следующую
            log.warning("Gemini %s did not translate: %s", model, error)
            continue
        best.update({k: v for k, v in got.items() if k not in best})
        if all(lang in best for lang in languages):
            break
    return best


async def translate(text: str, languages: list[str], limit: int = 40) -> dict[str, str]:
    """Переводит русский текст на языки languages. Возвращает только то, что получилось
    (может быть пусто, если нейросеть не ответила). Без ключа — TranslateUnavailable."""
    if not languages:
        return {}
    _get_client()  # без ключа сразу TranslateUnavailable
    try:
        return await asyncio.wait_for(_translate(text, languages, limit), timeout=TIMEOUT)
    except asyncio.TimeoutError:
        log.warning("Gemini translation timed out after %s s", TIMEOUT)
        return {}
