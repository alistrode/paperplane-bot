from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from app import keyboards, texts
from app.config import settings
from app.db import repo
from app.handlers.common import answer_cb, safe_edit
from app.services import shop
from app.texts import keys_block
from app.utils.formatting import chunks, esc, money
from app.utils.time import local_str, now_iso

router = Router(name="private.orders")


async def _titles() -> dict[int, str]:
    products = await repo.list_products(active_only=False)
    return {p["id"]: p["title"] for p in products}


@router.message(Command("orders"))
async def cmd_orders(message: Message) -> None:
    user_id = message.from_user.id
    orders = await repo.list_orders_by_user(user_id)
    if not orders:
        await message.answer(texts.ORDERS_EMPTY, reply_markup=keyboards.main_menu(settings.is_admin(user_id)))
        return
    titles = await _titles()
    lines = "\n".join(texts.order_line(o, titles.get(o["product_id"], "商品")) for o in orders)
    await message.answer(
        f"{texts.ORDERS_HEADER}\n\n{lines}",
        reply_markup=keyboards.orders_list(orders, titles),
    )


@router.callback_query(F.data == "orders:list")
async def cb_orders(cb: CallbackQuery) -> None:
    orders = await repo.list_orders_by_user(cb.from_user.id)
    if not orders:
        await safe_edit(cb, texts.ORDERS_EMPTY, keyboards.back_menu())
        await answer_cb(cb, "")
        return
    titles = await _titles()
    lines = "\n".join(texts.order_line(o, titles.get(o["product_id"], "商品")) for o in orders)
    await safe_edit(cb, f"{texts.ORDERS_HEADER}\n\n{lines}", keyboards.orders_list(orders, titles))
    await answer_cb(cb, "")


@router.message(Command("mykeys"))
async def cmd_mykeys(message: Message) -> None:
    orders = [
        o for o in await repo.list_orders_by_user(message.from_user.id, 30)
        if o["status"] == "delivered"
    ]
    if not orders:
        await message.answer(texts.MYKEYS_EMPTY)
        return
    titles = await _titles()
    await message.answer(texts.MYKEYS_HEADER)
    for order in orders[:5]:
        keys = await repo.get_order_keys(order["id"])
        if not keys:
            continue
        body = f"🧾 <code>{esc(order['order_no'])}</code> · {esc(titles.get(order['product_id'], '商品'))}\n{keys_block(keys)}"
        for part in chunks(body, 3500):
            await message.answer(part)


@router.callback_query(F.data == "orders:keys")
async def cb_mykeys(cb: CallbackQuery) -> None:
    orders = [
        o for o in await repo.list_orders_by_user(cb.from_user.id, 30)
        if o["status"] == "delivered"
    ]
    if not orders:
        await safe_edit(cb, texts.MYKEYS_EMPTY, keyboards.back_menu())
        await answer_cb(cb, "")
        return
    await safe_edit(cb, texts.MYKEYS_HEADER, keyboards.back_menu())
    titles = await _titles()
    for order in orders[:5]:
        keys = await repo.get_order_keys(order["id"])
        if not keys:
            continue
        body = f"🧾 <code>{esc(order['order_no'])}</code> · {esc(titles.get(order['product_id'], '商品'))}\n{keys_block(keys)}"
        for part in chunks(body, 3500):
            await cb.message.answer(part)
    await answer_cb(cb, "")


@router.callback_query(F.data.startswith("order:view:"))
async def cb_view(cb: CallbackQuery) -> None:
    order_id = int(cb.data.rsplit(":", 1)[1])
    order = await repo.get_order(order_id)
    if not order or order["user_id"] != cb.from_user.id:
        await answer_cb(cb, "订单不存在。", alert=True)
        return
    product = await repo.get_product(order["product_id"])
    title = product["title"] if product else "商品"
    text = (
        "🧾 <b>订单详情</b>\n\n"
        f"订单号：<code>{esc(order['order_no'])}</code>\n"
        f"商品：{esc(title)} × {order['quantity']}\n"
        f"金额：<b>{money(order['total_cents'], order['currency'])}</b>\n"
        f"状态：{texts.order_status(order['status'])}\n"
        f"创建：{local_str(order['created_at'], settings.timezone)}\n"
    )
    if order["status"] == "paid":
        text += "\n<i>已付款，等待客服发货。</i>"
    await safe_edit(cb, text, keyboards.order_view(order))
    await answer_cb(cb, "")


@router.callback_query(F.data.startswith("order:keys:"))
async def cb_keys(cb: CallbackQuery, bot: Bot) -> None:
    order_id = int(cb.data.rsplit(":", 1)[1])
    order = await repo.get_order(order_id)
    if not order or order["user_id"] != cb.from_user.id:
        await answer_cb(cb, "订单不存在。", alert=True)
        return
    keys = await repo.get_order_keys(order_id)
    if not keys:
        await answer_cb(cb, "这笔订单还没有卡密。", alert=True)
        return
    product = await repo.get_product(order["product_id"])
    await shop.send_keys(bot, cb.from_user.id, order, product or {"title": "商品"}, keys)
    await answer_cb(cb, "已重新发送")


@router.callback_query(F.data.startswith("order:paid:"))
async def cb_paid(cb: CallbackQuery, bot: Bot) -> None:
    order_id = int(cb.data.rsplit(":", 1)[1])
    order = await repo.get_order(order_id)
    if not order or order["user_id"] != cb.from_user.id:
        await answer_cb(cb, "订单不存在。", alert=True)
        return
    if order["status"] != "pending":
        await answer_cb(cb, f"当前状态：{texts.order_status(order['status'])}", alert=True)
        return
    await repo.set_order_status(order_id, "pending", note="买家点击了「我已付款」")
    product = await repo.get_product(order["product_id"]) or {"title": "商品"}
    await shop.notify_paid(bot, order, product)
    await safe_edit(cb, texts.PAY_CLICKED.format(order_no=esc(order["order_no"])), None)
    await answer_cb(cb, "已通知客服")


@router.callback_query(F.data.startswith("order:cancel:"))
async def cb_cancel(cb: CallbackQuery) -> None:
    order_id = int(cb.data.rsplit(":", 1)[1])
    order = await repo.get_order(order_id)
    if not order or order["user_id"] != cb.from_user.id:
        await answer_cb(cb, "订单不存在。", alert=True)
        return
    if order["status"] != "pending":
        await answer_cb(cb, f"当前状态：{texts.order_status(order['status'])}", alert=True)
        return
    await repo.set_order_status(order_id, "cancelled", closed_at=now_iso())
    await safe_edit(cb, texts.ORDER_CANCELLED.format(order_no=esc(order["order_no"])), keyboards.back_menu())
    await answer_cb(cb, "已取消")
