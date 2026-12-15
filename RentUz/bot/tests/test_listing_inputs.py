"""Форматы сумов и отправка фотографий на модерацию без вызовов Telegram."""
import asyncio
from decimal import Decimal
from unittest.mock import AsyncMock

import pytest

from handlers import payment
from services.listing_rules import parse_price


@pytest.mark.parametrize("currency", ["so'm", "so‘m", "so’m", "soʻm", "soʼm", "UZS", "сум"])
def test_price_in_sums(currency):
    assert parse_price(f"1 000 000 {currency}") == (Decimal(1000000), "UZS")


@pytest.mark.parametrize("count", [0, 1, 2, 10])
def test_moderation_photos(monkeypatch, count):
    photos = [{"file_id": f"fixture_{i}"} for i in range(count)]
    monkeypatch.setattr(payment, "get_order_photos", AsyncMock(return_value=photos))
    monkeypatch.setattr(payment, "_admin_card", lambda order: "Карточка")
    bot = AsyncMock()
    asyncio.run(payment.send_for_moderation(bot, {"id": 101}, "Модерация"))
    assert bot.send_message.await_count == 1
    assert bot.send_message.await_args.kwargs["reply_markup"].inline_keyboard
    if count == 1:
        bot.send_photo.assert_awaited_once_with(payment.OWNER_CHAT_ID, "fixture_0")
    else:
        bot.send_photo.assert_not_awaited()
    if count >= 2:
        bot.send_media_group.assert_awaited_once()
        chat, media = bot.send_media_group.await_args.args
        assert chat == payment.OWNER_CHAT_ID
        assert [item.media for item in media] == [p["file_id"] for p in photos]
    else:
        bot.send_media_group.assert_not_awaited()
