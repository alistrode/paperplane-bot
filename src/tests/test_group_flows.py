from __future__ import annotations

from app.db import repo
from tests.helpers import ADMIN_ID, GROUP_ID, cb_update, join_update, msg_update, texts_to


async def test_product_creation_fsm(env):
    dp, bot, session, errors = env
    await dp.feed_update(bot, msg_update(60, ADMIN_ID, "/addproduct", user_id=ADMIN_ID))
    assert not errors, errors
    await dp.feed_update(bot, msg_update(61, ADMIN_ID, "testprod", user_id=ADMIN_ID, message_id=2))
    await dp.feed_update(bot, msg_update(62, ADMIN_ID, "测试商品", user_id=ADMIN_ID, message_id=3))
    await dp.feed_update(bot, msg_update(63, ADMIN_ID, "9.9", user_id=ADMIN_ID, message_id=4))
    await dp.feed_update(bot, msg_update(64, ADMIN_ID, "-", user_id=ADMIN_ID, message_id=5))
    assert not errors, errors

    product = await repo.get_product_by_code("testprod")
    assert product is not None
    assert product["price_cents"] == 990

    await dp.feed_update(bot, msg_update(65, ADMIN_ID, "/addkeys testprod", user_id=ADMIN_ID, message_id=6))
    await dp.feed_update(bot, msg_update(66, ADMIN_ID, "K1\nK2\nK2", user_id=ADMIN_ID, message_id=7))
    assert not errors, errors
    assert await repo.count_keys(product["id"]) == 2


async def test_settings_toggle(env):
    dp, bot, session, errors = env
    await repo.upsert_chat(GROUP_ID, "Test Group", "supergroup")

    await dp.feed_update(
        bot, msg_update(70, GROUP_ID, "/settings", user_id=ADMIN_ID, chat_type="supergroup")
    )
    assert not errors, errors
    assert any("本群设置" in t for t in texts_to(session, GROUP_ID))

    await dp.feed_update(
        bot,
        cb_update(71, GROUP_ID, f"gset:{GROUP_ID}:antilink", user_id=ADMIN_ID, chat_type="supergroup"),
    )
    assert not errors, errors
    cfg = await repo.get_chat(GROUP_ID)
    assert cfg["antilink_enabled"] == 1

    await dp.feed_update(
        bot,
        cb_update(72, GROUP_ID, f"gset:{GROUP_ID}:antilink", user_id=ADMIN_ID, chat_type="supergroup"),
    )
    cfg = await repo.get_chat(GROUP_ID)
    assert cfg["antilink_enabled"] == 0


async def test_captcha_join_and_solve(env):
    dp, bot, session, errors = env
    await repo.upsert_chat(GROUP_ID, "Test Group", "supergroup")
    await repo.update_chat(GROUP_ID, captcha_enabled=1)
    from app.services import chats

    chats.invalidate(GROUP_ID)

    await dp.feed_update(bot, join_update(80, GROUP_ID, 500))
    assert not errors, errors
    assert "RestrictChatMember" in session.actions
    row = await repo.get_captcha(GROUP_ID, 500)
    assert row is not None

    await dp.feed_update(
        bot,
        cb_update(
            81, GROUP_ID, f"cap:{GROUP_ID}:500:{row['answer']}",
            user_id=500, chat_type="supergroup",
        ),
    )
    assert not errors, errors
    assert await repo.get_captcha(GROUP_ID, 500) is None
    assert any("验证通过" in t for t in texts_to(session, GROUP_ID))


async def test_welcome_on_join(env):
    dp, bot, session, errors = env
    await repo.upsert_chat(GROUP_ID, "Test Group", "supergroup")

    await dp.feed_update(bot, join_update(90, GROUP_ID, 501))
    assert not errors, errors
    assert any("欢迎加入" in t for t in texts_to(session, GROUP_ID))
