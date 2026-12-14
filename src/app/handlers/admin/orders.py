"""订单履约：确认收款、发卡、取消。"""

from __future__ import annotations

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command, CommandObject
from aiogram.types import CallbackQuery, Message

from app import keyboards, texts
from app.config import settings
from app.db import repo
from app.filters import IsSuperAdmin
from app.handlers.common import answer_cb, safe_edit
from app.services import shop
from app.utils.formatting import esc, mention, money
from app.utils.time import local_str, now_iso

router = Router(name="admin.orders")
router.message.filter(F.chat.type == "private", IsSuperAdmin())
router.callback_query.filter(F.message.chat.type == "private", IsSuperAdmin())


async def _order_text(order: dict) -> str:
    product = await repo.get_product(order["product_id"])
    user = await repo.get_user(order["user_id"])
    name = mention(order["user_id"], (user or {}).get("first_name") or "用户")
    return (
        "🧾 <b>订单详情</b>\n\n"
        f"订单号：<code>{esc(order['order_no'])}</code>\n"
        f"商品：{esc((product or {}).get('title', '商品'))} × {order['quantity']}\n"
        f"金额：<b>{money(order['total_cents'], order['currency'])}</b>\n"
        f"状态：{texts.order_status(order['status'])}\n"
        f"买家：{name}（<code>{order['user_id']}</code>）\n"
        f"创建：{local_str(order['created_at'], settings.timezone)}\n"
        f"付款方式：{esc(order.get('payment_method') or '-')}\n"
        f"备注：{esc(order.get('note') or '-')}"
    )


async def _list_orders(target: Message | CallbackQuery, status: str = "pending") -> None:
    orders = await repo.list_orders_by_status(status, 10)
    if not orders:
        text = f"没有状态为 {texts.order_status(status)} 的订单。"
        if isinstance(target, CallbackQuery):
            await safe_edit(target, text, keyboards.admin_panel())
            await answer_cb(target, "")
        else:
            await target.answer(text)
        return

    titles: dict[int, str] = {}
    for order in orders:
        product = await repo.get_product(order["product_id"])
        titles[order["product_id"]] = (product or {}).get("title", "商品")
    lines = "\n".join(texts.order_line(o, titles.get(o["product_id"], "商品")) for o in orders)
    text = f"<b>🧾 订单</b> · {texts.order_status(status)}\n\n{lines}"
    kb = keyboards.pending_orders(orders, titles)
    if isinstance(target, CallbackQuery):
        await safe_edit(target, text, kb)
        await answer_cb(target, "")
    else:
        await target.answer(text, reply_markup=kb)


@router.message(Command("orders"))
async def cmd_orders(message: Message, command: CommandObject) -> None:
    status = (command.args or "pending").strip() or "pending"
    if status not in texts.ORDER_STATUS:
        status = "pending"
    await _list_orders(message, status)


@router.callback_query(F.data == "admin:pending")
async def cb_pending(cb: CallbackQuery) -> None:
    await _list_orders(cb, "pending")


@router.callback_query(F.data.startswith("aorder:manage:"))
async def cb_manage(cb: CallbackQuery) -> None:
    order_id = int(cb.data.rsplit(":", 1)[1])
    order = await repo.get_order(order_id)
    if not order:
        await answer_cb(cb, "订单不存在。", alert=True)
        return
    await safe_edit(cb, await _order_text(order), keyboards.confirm_order(order_id))
    await answer_cb(cb, "")


async def _fulfill(bot: Bot, order: dict, confirm: bool, actor: int) -> tuple[bool, str]:
    if confirm and order["status"] == "pending":
        await repo.mark_paid(order["id"], "manual", str(actor))
        order = await repo.get_order(order["id"]) or order

    product = await repo.get_product(order["product_id"])

    if order["status"] == "delivered" and not confirm:
        keys = await repo.get_order_keys(order["id"])
        if not keys:
            return False, "这笔订单没有可补发的卡密。"
        ok = await shop.send_keys(
            bot, order["user_id"], order, product or {"title": "商品"}, keys
        )
        return (True, f"已补发 {len(keys)} 条卡密。") if ok else (False, "补发失败，用户可能已拉黑机器人。")

    if order["status"] not in {"paid"}:
        return False, f"当前状态 {texts.order_status(order['status'])}，不能发货。"

    ok, keys, reason = await shop.deliver(bot, order, product)
    if not ok:
        try:
            await bot.send_message(
                order["user_id"],
                f"💳 订单 <code>{esc(order['order_no'])}</code> 已确认收款，但暂时缺货。\n"
                "补货后客服会立即发卡，也可以在 /support 里催一下。",
            )
        except TelegramAPIError:
            pass
        return False, reason
    return True, f"已发货 {len(keys)} 条卡密。"


@router.callback_query(F.data.startswith("aorder:confirm:"))
async def cb_confirm(cb: CallbackQuery, bot: Bot) -> None:
    order_id = int(cb.data.rsplit(":", 1)[1])
    order = await repo.get_order(order_id)
    if not order:
        await answer_cb(cb, "订单不存在。", alert=True)
        return
    ok, detail = await _fulfill(bot, order, confirm=True, actor=cb.from_user.id)
    await answer_cb(cb, detail, alert=not ok)
    order = await repo.get_order(order_id) or order
    await safe_edit(cb, await _order_text(order), keyboards.confirm_order(order_id))


@router.callback_query(F.data.startswith("aorder:deliver:"))
async def cb_deliver(cb: CallbackQuery, bot: Bot) -> None:
    order_id = int(cb.data.rsplit(":", 1)[1])
    order = await repo.get_order(order_id)
    if not order:
        await answer_cb(cb, "订单不存在。", alert=True)
        return
    ok, detail = await _fulfill(bot, order, confirm=False, actor=cb.from_user.id)
    await answer_cb(cb, detail, alert=not ok)
    order = await repo.get_order(order_id) or order
    await safe_edit(cb, await _order_text(order), keyboards.confirm_order(order_id))


@router.callback_query(F.data.startswith("aorder:cancel:"))
async def cb_cancel(cb: CallbackQuery) -> None:
    order_id = int(cb.data.rsplit(":", 1)[1])
    order = await repo.get_order(order_id)
    if not order:
        await answer_cb(cb, "订单不存在。", alert=True)
        return
    if order["status"] in {"delivered", "cancelled"}:
        await answer_cb(cb, "这个状态不能取消。", alert=True)
        return
    await repo.set_order_status(order_id, "cancelled", closed_at=now_iso())
    order = await repo.get_order(order_id) or order
    await safe_edit(cb, await _order_text(order), keyboards.confirm_order(order_id))
    await answer_cb(cb, "已取消")


async def _by_no(message: Message, command: CommandObject, action: str, bot: Bot) -> None:
    order_no = (command.args or "").strip()
    order = await repo.get_order_by_no(order_no)
    if not order:
        await message.reply("找不到这个订单号。")
        return
    if action == "cancel":
        if order["status"] in {"delivered", "cancelled"}:
            await message.reply("这个状态不能取消。")
            return
        await repo.set_order_status(order["id"], "cancelled", closed_at=now_iso())
        await message.reply(f"🚫 订单 {esc(order['order_no'])} 已取消。")
        return
    ok, detail = await _fulfill(bot, order, confirm=action == "confirm", actor=message.from_user.id)
    await message.reply(("✅ " if ok else "⚠️ ") + esc(detail))


@router.message(Command("confirm"))
async def cmd_confirm(message: Message, command: CommandObject, bot: Bot) -> None:
    await _by_no(message, command, "confirm", bot)


@router.message(Command("deliver"))
async def cmd_deliver(message: Message, command: CommandObject, bot: Bot) -> None:
    await _by_no(message, command, "deliver", bot)


@router.message(Command("cancelorder"))
async def cmd_cancelorder(message: Message, command: CommandObject, bot: Bot) -> None:
    await _by_no(message, command, "cancel", bot)
