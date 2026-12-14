from __future__ import annotations

import json

import pytest_asyncio
from aiogram.types import User

from app.db import repo
from app.services import broadcast, moderation
from app.services.payments import HmacWebhookProvider
from tests.fakes import make_bot


@pytest_asyncio.fixture
async def svc(tmp_path):
    try:
        await repo.close()
    except Exception:  # noqa: BLE001
        pass
    await repo.connect(str(tmp_path / "svc.db"))
    bot, session = make_bot()
    try:
        yield bot, session
    finally:
        await repo.close()


class TestPaymentWebhook:
    def test_valid_signature_roundtrip(self):
        provider = HmacWebhookProvider("topsecret")
        body = json.dumps({"order_no": "PP1", "amount_cents": 990}).encode()
        sig = provider.sign(body)
        assert provider.verify_callback(body, sig) == {"order_no": "PP1", "amount_cents": 990}

    def test_bad_signature(self):
        provider = HmacWebhookProvider("topsecret")
        body = b'{"order_no": "PP1"}'
        assert provider.verify_callback(body, "deadbeef") is None
        assert provider.verify_callback(body, None) is None

    def test_empty_secret_rejects_everything(self):
        provider = HmacWebhookProvider("")
        body = b'{"order_no": "PP1"}'
        assert provider.verify_callback(body, provider.sign(body)) is None

    def test_malformed_json(self):
        provider = HmacWebhookProvider("k")
        body = b"not-json"
        assert provider.verify_callback(body, provider.sign(body)) is None


async def test_broadcast_users(svc):
    bot, session = svc
    for i in range(3):
        await repo.upsert_user(1000 + i, f"u{i}", f"U{i}")
    await repo.set_user_blocked(1000, True)

    result = await broadcast.run(bot, "users", "hello")
    assert result["sent"] == 2, "拉黑用户不参与群发"
    assert result["failed"] == 0
    assert len(session.sent) == 2


async def test_broadcast_groups(svc):
    bot, session = svc
    await repo.upsert_chat(-1001, "G1", "supergroup")
    await repo.upsert_chat(-1002, "G2", "supergroup")
    await repo.set_chat_active(-1002, False)
    result = await broadcast.run(bot, "groups", "hello")
    assert result["sent"] == 1
    assert session.sent[0][0] == -1001


async def test_warn_escalation_mutes(svc):
    bot, session = svc
    cfg = {"tg_id": -100, "title": "G", "warn_limit": 2, "warn_action": "mute", "mute_minutes": 10}
    user = User(id=555, is_bot=False, first_name="Spammer")

    count, action = await moderation.warn_user(bot, cfg, -100, user, "spam", 1)
    assert (count, action) == (1, "")
    assert await repo.count_warns(-100, 555) == 1

    count, action = await moderation.warn_user(bot, cfg, -100, user, "spam again", 1)
    assert count == 2 and action == "mute"
    assert "RestrictChatMember" in session.actions
    assert await repo.count_warns(-100, 555) == 0, "处罚后警告清零"
