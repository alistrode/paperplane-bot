

async def test_user_upsert_and_counts(db):
    user = await db.upsert_user(1001, "alice", "Alice")
    assert user["tg_id"] == 1001
    assert await db.count_users() == 1

    again = await db.upsert_user(1001, "alice2", "Alice2")
    assert again["id"] == user["id"]
    assert again["username"] == "alice2"
    assert await db.count_users() == 1

    await db.set_user_blocked(1001, True)
    assert await db.count_users() == 0
    assert await db.count_users(active_only=False) == 1


async def test_chat_settings_whitelist(db):
    chat = await db.upsert_chat(-100123, "Test Group", "supergroup")
    assert chat["welcome_enabled"] == 1
    await db.update_chat(-100123, welcome_enabled=0, captcha_enabled=1, title="新名字", hacked="x")
    chat = await db.get_chat(-100123)
    assert chat["welcome_enabled"] == 0
    assert chat["captcha_enabled"] == 1
    assert chat["title"] == "新名字"
    assert "hacked" not in chat


async def test_warns(db):
    assert await db.add_warn(-100, 5, 1, "spam") == 1
    assert await db.add_warn(-100, 5, 1, "spam2") == 2
    assert await db.remove_last_warn(-100, 5) is True
    assert await db.count_warns(-100, 5) == 1
    assert await db.clear_warns(-100, 5) == 1
    assert await db.count_warns(-100, 5) == 0


async def test_shop_order_delivery_flow(db):
    product = await db.create_product("vip", "VIP 月卡", "一个月", 1000)
    assert await db.add_keys(product["id"], ["KEY-1", "KEY-2", "KEY-1"]) == 2
    assert await db.count_keys(product["id"]) == 2

    order = await db.create_order(1001, product, 1)
    assert order["status"] == "pending"
    assert order["total_cents"] == 1000

    assert (await db.deliver_order(order["id"]))[0] is False, "未付款不可发货"
    assert await db.mark_paid(order["id"], "manual") is True
    assert await db.mark_paid(order["id"], "manual") is False, "重复支付需幂等"

    ok, keys, reason = await db.deliver_order(order["id"])
    assert ok and keys == ["KEY-1"] and reason == ""

    refreshed = await db.get_order(order["id"])
    assert refreshed["status"] == "delivered"
    assert await db.get_order_keys(order["id"]) == ["KEY-1"]
    assert await db.count_keys(product["id"]) == 1


async def test_deliver_insufficient_stock_keeps_order_paid(db):
    product = await db.create_product("p2", "P2", "", 500)
    await db.add_keys(product["id"], ["A"])
    order = await db.create_order(1, product, 2)
    await db.mark_paid(order["id"])
    ok, keys, reason = await db.deliver_order(order["id"])
    assert not ok and keys == [] and "库存不足" in reason
    assert (await db.get_order(order["id"]))["status"] == "paid"


async def test_ticket_flow(db):
    await db.upsert_user(7, "bob", "Bob")
    ticket = await db.create_ticket(7, "购买问题", "我付款了但没有收到卡")
    assert ticket["status"] == "open"
    msg_id = await db.add_ticket_message(ticket["id"], 7, "还有人在吗")
    await db.attach_relay(msg_id, 999, 42)
    relay = await db.get_ticket_by_relay(999, 42)
    assert relay["ticket_id"] == ticket["id"]

    assert await db.close_ticket(ticket["id"]) is True
    assert await db.get_open_ticket_for_user(7) is None


async def test_faq_match_prefers_longest(db):
    await db.add_faq("退款", "退款请提供订单号")
    await db.add_faq("退款政策", "48 小时内可退")
    assert (await db.match_faq("请问你们的退款政策是什么"))["keyword"] == "退款政策"
    assert await db.match_faq("你好") is None


async def test_scheduled_pushes(db):
    await db.create_scheduled("users", "hello", "2020-01-01T00:00:00+00:00")
    await db.create_scheduled("users", "future", "2999-01-01T00:00:00+00:00")
    due = await db.due_scheduled()
    assert len(due) == 1 and due[0]["text"] == "hello"
    await db.mark_scheduled(due[0]["id"], "sent")
    assert await db.due_scheduled() == []


async def test_stats(db):
    product = await db.create_product("p3", "P3", "", 2000)
    await db.add_keys(product["id"], ["K1", "K2"])
    order = await db.create_order(1, product, 1)
    await db.mark_paid(order["id"])
    s = await db.stats()
    assert s["users"] == 0
    assert s["products"] == 1
    assert s["stock"] == 2
    assert s["revenue"] == 2000
    assert s["orders"] == 1


async def test_settings(db):
    assert await db.get_setting("missing", "fallback") == "fallback"
    await db.set_setting("payment_info", "扫码后联系客服")
    assert await db.get_setting("payment_info") == "扫码后联系客服"
