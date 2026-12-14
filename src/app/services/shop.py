"""商品、订单、发卡。"""

from __future__ import annotations

from typing import Any

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.types import InlineKeyboardMarkup, User as TgUser

from app.config import settings
from app.db import repo
from app.keyboards import confirm_order
from app.texts import DEFAULT_PAYMENT_INFO, KEYS_DELIVERED, keys_block
from app.utils.formatting import chunks, esc, mention, money

MAX_QTY = 10


async def payment_instructions() -> str:
    return (await repo.get_setting("payment_info")) or DEFAULT_PAYMENT_INFO


async def stock(product_id: int) -> int:
    return await repo.count_keys(product_id)


async def create_order(user_id: int, product: dict[str, Any], qty: int) -> tuple[dict | None, str]:
    qty = max(1, min(int(qty), MAX_QTY))
    available = await stock(product["id"])
    if available < qty:
        return None, f"库存只剩 {available} 件，换个数量试试。"
    order = await repo.create_order(user_id, product, qty)
    return order, ""


async def send_keys(bot: Bot, user_id: int, order: dict, product: dict, keys: list[str]) -> bool:
    text = KEYS_DELIVERED.format(
        order_no=esc(order["order_no"]),
        title=esc(product["title"]),
        qty=order["quantity"],
        keys=keys_block(keys),
    )
    ok = True
    for part in chunks(text, 3500):
        try:
            await bot.send_message(user_id, part)
        except TelegramAPIError:
            ok = False
    return ok


async def deliver(bot: Bot, order: dict, product: dict | None = None) -> tuple[bool, list[str], str]:
    ok, keys, reason = await repo.deliver_order(order["id"])
    if not ok:
        return False, [], reason
    product = product or await repo.get_product(order["product_id"]) or {}
    if product:
        await send_keys(bot, order["user_id"], order, product, keys)
    return True, keys, ""


async def notify_admins(bot: Bot, text: str, kb: InlineKeyboardMarkup | None = None) -> int:
    sent = 0
    for admin_id in settings.admins:
        try:
            await bot.send_message(admin_id, text, reply_markup=kb)
            sent += 1
        except TelegramAPIError:
            continue
    return sent


async def notify_new_order(bot: Bot, order: dict, product: dict, user: TgUser) -> None:
    text = (
        "🧾 <b>新订单待确认</b>\n\n"
        f"订单号：<code>{esc(order['order_no'])}</code>\n"
        f"商品：{esc(product['title'])} × {order['quantity']}\n"
        f"金额：<b>{money(order['total_cents'], order['currency'])}</b>\n"
        f"买家：{mention(user.id, user.full_name)}"
        f"（<code>{user.id}</code>）"
    )
    await notify_admins(bot, text, confirm_order(order["id"]))


async def notify_paid(bot: Bot, order: dict, product: dict) -> None:
    text = (
        "💳 <b>买家表示已付款</b>\n\n"
        f"订单号：<code>{esc(order['order_no'])}</code>\n"
        f"商品：{esc(product['title'])} × {order['quantity']}\n"
        f"金额：<b>{money(order['total_cents'], order['currency'])}</b>\n\n"
        "核对到账后点下面的按钮发货。"
    )
    await notify_admins(bot, text, confirm_order(order["id"]))
