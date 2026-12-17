"""Проверки защиты: python -m pytest tests (из папки RentUz/bot).
Нужны фиктивные переменные окружения — их задаёт conftest.py."""
import asyncio

import pytest
from aiohttp.test_utils import TestClient, TestServer

import security
from security import FloodMiddleware, RateLimiter, SecurityMonitor


def test_rate_limiter_blocks_after_limit():
    rl = RateLimiter(limit=3, period=60)
    assert [rl.allow("ip", now=t) for t in (0, 1, 2, 3)] == [True, True, True, False]
    assert rl.allow("other", now=3)            # другой IP не страдает
    assert rl.allow("ip", now=70)               # окно прошло — снова можно


def test_monitor_alerts_once_on_spike():
    sent = []
    mon = SecurityMonitor(threshold=5, window=600, cooldown=1800)
    mon._send = sent.append
    for i in range(12):
        mon.record("webhook_bad_secret", "1.2.3.4", now=i)
    assert len(sent) == 1 and "неверным секретом" in sent[0] and "1.2.3.4" in sent[0]
    for i in range(5):
        mon.record("admin_denied", "tg:42", now=2000 + i)
    assert len(sent) == 2                       # после паузы — новое оповещение


@pytest.fixture
def app(monkeypatch):
    from aiogram import Bot, Dispatcher
    from web import server

    async def fake_listings():
        return [{"id": 1, "order_number": "R-1", "property_type": "apartment", "rooms": 2, "city": "Ташкент",
                 "district": "<img src=x onerror=alert(1)>", "area": 50, "price_uzs": 1000, "purpose": "rent",
                 "status": "published", "description": "<script>alert(1)</script>", "photo_ids": [], "phone": "+998901234567",
                 "contact_username": "test", "contact_name": "A", "property_floor": 3, "published_at": None}]

    async def fake_ads():
        return []

    monkeypatch.setattr(server.db, "published_listings_with_photos", fake_listings)
    monkeypatch.setattr(server.db, "active_ads", fake_ads)
    server._json_cache.clear()
    monkeypatch.setattr(security, "API_PER_IP", RateLimiter(limit=5, period=60))
    monkeypatch.setattr(security, "monitor", SecurityMonitor(threshold=1000))
    bot = Bot(token="123456789:AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA")
    return server.build_app(bot, Dispatcher(), public_url="https://api.example", webhook_secret="s3cret-long-value")


@pytest.mark.asyncio
async def test_http_headers_rate_limit_and_webhook(app):
    async with TestClient(TestServer(app)) as client:
        r = await client.get("/health")
        assert r.status == 200
        assert r.headers["X-Content-Type-Options"] == "nosniff"
        assert r.headers["X-Frame-Options"] == "DENY"
        assert "max-age" in r.headers["Strict-Transport-Security"]
        assert "aiohttp" not in r.headers.get("Server", "").lower() and "python" not in r.headers.get("Server", "").lower()

        codes = [(await client.get("/api/listings", headers={"X-Forwarded-For": "9.9.9.9"})).status for _ in range(7)]
        assert codes[:5] == [200] * 5 and codes[5:] == [429, 429]
        assert (await client.get("/api/listings", headers={"X-Forwarded-For": "8.8.8.8"})).status == 200
        assert any(k == "rate_limit" for _, k, _ in security.monitor.events)

        r = await client.post("/webhook", json={"update_id": 1}, headers={"X-Telegram-Bot-Api-Secret-Token": "wrong"})
        assert r.status == 401
        assert any(k == "webhook_bad_secret" for _, k, _ in security.monitor.events)

        r = await client.get("/api/photo/abc")
        assert r.status == 404 and r.headers["X-Content-Type-Options"] == "nosniff"

        big = await client.post("/webhook", data=b"x" * (2 * 1024 * 1024),
                                headers={"X-Telegram-Bot-Api-Secret-Token": "s3cret-long-value"})
        assert big.status in (401, 413)


@pytest.mark.asyncio
async def test_flood_middleware_drops_spam_but_not_owner():
    class U:
        def __init__(self, i): self.id = i
    mw = FloodMiddleware(owner_id=1, limit=3, period=10)
    calls = []

    async def handler(event, data):
        calls.append(data["event_from_user"].id)

    for _ in range(6):
        await mw(handler, None, {"event_from_user": U(7)})
        await mw(handler, None, {"event_from_user": U(1)})
    assert calls.count(7) == 3 and calls.count(1) == 6


def test_dispatcher_builds_with_all_handlers():
    import bot
    dp = bot.create_dispatcher()
    assert len(dp.sub_routers) == 7  # + menu_admin (/buttons)


def test_dsn_forces_ssl():
    from database.db import _clean_dsn
    assert "sslmode=require" in _clean_dsn("postgresql://u:p@ep-x.neon.tech/db?channel_binding=require")
    assert "sslmode=verify-full" in _clean_dsn("postgresql://u:p@h/db?sslmode=verify-full")
    assert "sslmode" not in _clean_dsn("postgresql://u:p@localhost/db")
