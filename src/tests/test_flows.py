from __future__ import annotations

from app.db import repo
from tests.helpers import ADMIN_ID, GROUP_ID, USER_ID, cb_update, msg_update, texts_to


async def test_start_and_help(env):
    dp, bot, session, errors = env
    await dp.feed_update(bot, msg_update(1, USER_ID, "/start"))
    assert not errors, errors
    assert any("纸飞机" in t for t in texts_to(session, USER_ID))
    user = await repo.get_user(USER_ID)
    assert user is not None

    await dp.feed_update(bot, msg_update(2, USER_ID, "/help"))
    assert not errors, errors
    assert any("使用指南" in t for t in texts_to(session, USER_ID))


async def test_shop_buy_confirm_and_keys(env):
    dp, bot, session, errors = env
    product = await repo.create_product("vip", "VIP 月卡", "测试商品", 990)
    await repo.add_keys(product["id"], ["KEY-A", "KEY-B"])

    await dp.feed_update(bot, msg_update(10, USER_ID, "/shop"))
    assert not errors, errors
    assert any("自助商店" in t for t in texts_to(session, USER_ID))

    await dp.feed_update(bot, cb_update(11, USER_ID, f"shop:view:{product['id']}"))
    assert not errors, errors
    assert any("VIP 月卡" in text for _, text in session.edits)

    await dp.feed_update(bot, cb_update(12, USER_ID, f"shop:qty:{product['id']}"))
    assert not errors, errors

    await dp.feed_update(bot, cb_update(13, USER_ID, f"shop:buy:{product['id']}:1"))
    assert not errors, errors
    orders = await repo.list_orders_by_user(USER_ID)
    assert len(orders) == 1
    order = orders[0]
    assert order["status"] == "pending"
    assert any("新订单待确认" in t for t in texts_to(session, ADMIN_ID))

    await dp.feed_update(bot, cb_update(14, USER_ID, f"order:paid:{order['id']}"))
    assert not errors, errors
    assert any("买家表示已付款" in t for t in texts_to(session, ADMIN_ID))

    await dp.feed_update(
        bot, cb_update(15, ADMIN_ID, f"aorder:confirm:{order['id']}", user_id=ADMIN_ID)
    )
    assert not errors, errors
    order = await repo.get_order(order["id"])
    assert order["status"] == "delivered"
    assert any("KEY-A" in t for t in texts_to(session, USER_ID))

    await dp.feed_update(bot, msg_update(16, USER_ID, "/mykeys"))
    assert not errors, errors
    assert any("KEY-A" in t for t in texts_to(session, USER_ID))


async def test_group_antilink_and_command(env):
    dp, bot, session, errors = env
    await repo.upsert_chat(GROUP_ID, "Test Group", "supergroup")
    await repo.update_chat(GROUP_ID, antilink_enabled=1, title="Test Group")

    await dp.feed_update(
        bot, msg_update(20, GROUP_ID, "看这个 https://spam.example", chat_type="supergroup")
    )
    assert not errors, errors
    assert "DeleteMessage" in session.actions
    assert await repo.count_warns(GROUP_ID, USER_ID) == 1

    await dp.feed_update(bot, msg_update(21, GROUP_ID, "/rules", chat_type="supergroup", message_id=2))
    assert not errors, errors
    assert any("群规" in t for t in texts_to(session, GROUP_ID))


async def test_group_admin_ban_requires_rights(env):
    dp, bot, session, errors = env
    await repo.upsert_chat(GROUP_ID, "Test Group", "supergroup")

    # 普通成员执行 /ban 不应生效
    await dp.feed_update(
        bot, msg_update(30, GROUP_ID, "/ban", user_id=USER_ID, chat_type="supergroup")
    )
    assert not errors, errors
    assert "BanChatMember" not in session.actions

    # 管理员执行 /ban 123456789
    await dp.feed_update(
        bot, msg_update(31, GROUP_ID, "/ban 123456789", user_id=ADMIN_ID, chat_type="supergroup")
    )
    assert not errors, errors
    assert "BanChatMember" in session.actions


async def test_support_ticket_flow(env):
    dp, bot, session, errors = env
    await dp.feed_update(bot, msg_update(40, USER_ID, "/support"))
    assert not errors, errors
    assert any("描述你的问题" in t for t in texts_to(session, USER_ID))

    await dp.feed_update(bot, msg_update(41, USER_ID, "我付款了但是没有收到卡密", message_id=2))
    assert not errors, errors
    ticket = await repo.get_open_ticket_for_user(USER_ID)
    assert ticket is not None
    assert any("工单" in t for t in texts_to(session, ADMIN_ID))

    await dp.feed_update(bot, msg_update(42, USER_ID, "还在吗", message_id=3))
    assert not errors, errors
    assert any("用户追加" in t for t in texts_to(session, ADMIN_ID))


async def test_admin_panel(env):
    dp, bot, session, errors = env
    await dp.feed_update(bot, msg_update(50, ADMIN_ID, "/admin", user_id=ADMIN_ID))
    assert not errors, errors
    assert any("管理后台" in t for t in texts_to(session, ADMIN_ID))

    await dp.feed_update(bot, msg_update(51, USER_ID, "/admin"))
    assert not errors, errors
    assert not any("管理后台" in t for t in texts_to(session, USER_ID))
