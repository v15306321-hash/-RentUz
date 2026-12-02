"""Защита бота и его HTTP-API.

* RateLimiter — ограничение частоты запросов (с одного IP / от одного пользователя),
  чтобы боты не могли перебирать и заваливать сервис запросами;
* SecurityMonitor — считает подозрительные события (неверный секрет webhook,
  чужие попытки админ-команд, превышение лимитов) и при всплеске присылает
  администратору сообщение в Telegram;
* http_security_middleware — лимиты и защитные заголовки для всех HTTP-ответов;
* FloodMiddleware — антифлуд для сообщений и нажатий кнопок в боте.
"""
from __future__ import annotations

import asyncio
import logging
import time
from collections import Counter, deque
from typing import Any, Awaitable, Callable

from aiohttp import web

log = logging.getLogger("security")


class RateLimiter:
    """Скользящее окно: не больше `limit` событий за `period` секунд на один ключ."""

    def __init__(self, limit: int, period: float, max_keys: int = 20000):
        self.limit, self.period, self.max_keys = limit, period, max_keys
        self._hits: dict[Any, deque[float]] = {}

    def allow(self, key: Any, now: float | None = None) -> bool:
        now = time.monotonic() if now is None else now
        hits = self._hits.get(key)
        if hits is None:
            if len(self._hits) >= self.max_keys:
                self._cleanup(now)
            hits = self._hits[key] = deque()
        while hits and now - hits[0] > self.period:
            hits.popleft()
        if len(hits) >= self.limit:
            return False
        hits.append(now)
        return True

    def _cleanup(self, now: float) -> None:
        for key in [k for k, v in self._hits.items() if not v or now - v[-1] > self.period]:
            del self._hits[key]
        if len(self._hits) >= self.max_keys:  # всё ещё переполнено — сбрасываем самые старые
            for key in list(self._hits)[: len(self._hits) // 2]:
                del self._hits[key]


class SecurityMonitor:
    """Всплеск подозрительных событий → сообщение администратору (не чаще раза в `cooldown`)."""

    def __init__(self, threshold: int = 20, window: float = 600, cooldown: float = 1800):
        self.threshold, self.window, self.cooldown = threshold, window, cooldown
        self.events: deque[tuple[float, str, str]] = deque(maxlen=5000)
        self._last_alert = -float("inf")
        self._notify: Callable[[str], Awaitable[Any]] | None = None
        self._tasks: set[asyncio.Task] = set()

    def attach(self, notify: Callable[[str], Awaitable[Any]]) -> None:
        self._notify = notify

    def record(self, kind: str, source: Any = "", now: float | None = None) -> None:
        now = time.monotonic() if now is None else now
        self.events.append((now, kind, str(source)))
        log.warning("security event: %s from %s", kind, source)
        while self.events and now - self.events[0][0] > self.window:
            self.events.popleft()
        if len(self.events) >= self.threshold and now - self._last_alert >= self.cooldown:
            self._last_alert = now
            self._send(self.report())

    def report(self) -> str:
        kinds = Counter(kind for _, kind, _ in self.events)
        sources = Counter(src for _, _, src in self.events if src)
        names = {
            "webhook_bad_secret": "запросы к webhook с неверным секретом",
            "admin_denied": "попытки чужих людей нажать админ-кнопки / команды",
            "rate_limit": "превышение лимита запросов к API сайта",
            "flood": "флуд сообщениями в боте",
        }
        lines = [f"⚠️ Всплеск подозрительной активности: {len(self.events)} событий за {int(self.window // 60)} мин."]
        lines += [f"• {names.get(k, k)}: {n}" for k, n in kinds.most_common()]
        if sources:
            lines.append("Источники: " + ", ".join(f"{s} ({n})" for s, n in sources.most_common(5)))
        lines.append("Бот продолжает работать, лишние запросы отклоняются автоматически.")
        return "\n".join(lines)

    def _send(self, text: str) -> None:
        log.error("SECURITY ALERT\n%s", text)
        if not self._notify:
            return
        try:
            task = asyncio.get_running_loop().create_task(self._notify(text))
        except RuntimeError:  # нет цикла событий (тесты)
            return
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)


monitor = SecurityMonitor()

# --------------------------------------------------------------------- HTTP

# Сайт делает 2 запроса к API на открытие страницы плюс фото (до ~10 на объявление).
# У мобильных операторов многие абоненты выходят с одного IP, поэтому лимит с запасом.
API_PER_IP = RateLimiter(limit=600, period=60)
API_GLOBAL = RateLimiter(limit=10000, period=60, max_keys=1)

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
    "Cross-Origin-Resource-Policy": "cross-origin",  # фото и баннеры показываются на сайте (другой домен)
}


def client_ip(request: web.Request) -> str:
    forwarded = request.headers.get("X-Forwarded-For", "")
    return (forwarded.split(",")[0].strip() if forwarded else "") or request.remote or "?"


def _secure(response: web.StreamResponse) -> None:
    for name, value in SECURITY_HEADERS.items():
        response.headers.setdefault(name, value)
    response.headers["Server"] = "rent-uz"  # не раскрываем версию aiohttp/Python


@web.middleware
async def http_security_middleware(request: web.Request, handler):
    ip = client_ip(request)
    is_api = request.path.startswith("/api/")
    if is_api and not (API_PER_IP.allow(ip) and API_GLOBAL.allow("all")):
        monitor.record("rate_limit", ip)
        response = web.json_response({"error": "too many requests"}, status=429, headers={"Retry-After": "60"})
        _secure(response)
        return response
    try:
        response = await handler(request)
    except web.HTTPException as exc:
        if request.path == "/webhook" and exc.status in (401, 403):
            monitor.record("webhook_bad_secret", ip)
        _secure(exc)
        raise
    if request.path == "/webhook" and response.status in (401, 403):
        monitor.record("webhook_bad_secret", ip)
    _secure(response)
    return response


async def _on_prepare(_request: web.Request, response: web.StreamResponse) -> None:
    response.headers["Server"] = "rent-uz"


def install_http_security(app: web.Application) -> None:
    app.middlewares.append(http_security_middleware)
    app.on_response_prepare.append(_on_prepare)


# ----------------------------------------------------------------- Telegram

class FloodMiddleware:
    """Больше 25 сообщений/нажатий за 10 секунд от одного человека — лишние молча пропускаем."""

    def __init__(self, owner_id: int, limit: int = 25, period: float = 10):
        self.owner_id = owner_id
        self.limiter = RateLimiter(limit=limit, period=period)
        self._reported = RateLimiter(limit=1, period=300)

    async def __call__(self, handler, event, data: dict):
        user = data.get("event_from_user")
        if user and user.id != self.owner_id and not self.limiter.allow(user.id):
            if self._reported.allow(user.id):
                monitor.record("flood", f"tg:{user.id}")
            return None
        return await handler(event, data)


MAX_RECEIPT_BYTES = 10 * 1024 * 1024  # чек в PDF — не больше 10 МБ, только .pdf


def admin_denied(user_id: int | None, action: str = "") -> None:
    """Вызывать, когда не-администратор пытается выполнить админ-действие."""
    monitor.record("admin_denied", f"tg:{user_id}" + (f" {action}" if action else ""))
