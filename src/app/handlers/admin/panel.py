"""超级管理员：主面板、统计、全局键值、用户管理。"""

from __future__ import annotations

import re

from aiogram import F, Router
from aiogram.filters import Command, CommandObject
from aiogram.types import CallbackQuery, Message

from app import keyboards, texts
from app.config import settings
from app.db import repo
from app.filters import IsSuperAdmin
from app.handlers.common import answer_cb, safe_edit
from app.utils.formatting import esc, money
from app.utils.time import local_str, now_iso

router = Router(name="admin.panel")
router.message.filter(F.chat.type == "private", IsSuperAdmin())
router.callback_query.filter(F.message.chat.type == "private", IsSuperAdmin())


async def panel_text() -> str:
    s = await repo.stats()
    return texts.ADMIN_PANEL.format(
        users=s["users"],
        users_total=s["users_total"],
        chats=s["chats"],
        products=s["products"],
        stock=s["stock"],
        orders=s["orders"],
        pending_orders=s["pending_orders"],
        open_tickets=s["open_tickets"],
        revenue=money(s["revenue"], settings.currency),
        revenue_today=money(s["revenue_today"], settings.currency),
    )


@router.message(Command("admin", "panel"))
async def cmd_admin(message: Message) -> None:
    await message.answer(await panel_text() + texts.ADMIN_HELP_HINT, reply_markup=keyboards.admin_panel())


@router.callback_query(F.data == "admin:panel")
async def cb_admin(cb: CallbackQuery) -> None:
    await safe_edit(cb, await panel_text() + texts.ADMIN_HELP_HINT, keyboards.admin_panel())
    await answer_cb(cb, "")


@router.message(Command("ahelp"))
async def cmd_ahelp(message: Message) -> None:
    await message.answer(texts.HELP_ADMIN)


@router.message(Command("stats"))
async def cmd_stats(message: Message) -> None:
    s = await repo.stats()
    text = (
        await panel_text()
        + "\n\n<b>细分</b>\n"
        f"累计用户：{s['users_total']} · 可触达：{s['users']}\n"
        f"群组：{s['chats']} · 商品：{s['products']} · 库存：{s['stock']}\n"
        f"订单总数：{s['orders']} · 待处理：{s['pending_orders']}\n"
        f"工单待回复：{s['open_tickets']}\n"
        f"总营收：{money(s['revenue'], settings.currency)}\n"
        f"今日营收：{money(s['revenue_today'], settings.currency)}\n"
        f"当前时间：{local_str(now_iso(), settings.timezone, '%Y-%m-%d %H:%M:%S')}"
    )
    await message.answer(text, reply_markup=keyboards.admin_panel())


@router.callback_query(F.data == "admin:stats")
async def cb_stats(cb: CallbackQuery) -> None:
    await safe_edit(cb, await panel_text(), keyboards.admin_panel())
    await answer_cb(cb, "")


@router.message(Command("set"))
async def cmd_set(message: Message, command: CommandObject) -> None:
    args = (command.args or "").strip()
    key, _, value = args.partition(" ")
    if not re.fullmatch(r"[a-z0-9_]{2,32}", key or "") or not value.strip():
        await message.reply("用法：/set 键 值\n常用键：payment_info、shop_title、support_hours")
        return
    await repo.set_setting(key, value.strip())
    await message.reply(f"✅ 已设置 <code>{esc(key)}</code>")


@router.message(Command("get"))
async def cmd_get(message: Message, command: CommandObject) -> None:
    key = (command.args or "").strip()
    if not key:
        await message.reply("用法：/get 键")
        return
    value = await repo.get_setting(key)
    await message.reply(f"<code>{esc(key)}</code> = {esc(value) if value else '（未设置）'}")


@router.message(Command("user"))
async def cmd_user(message: Message, command: CommandObject) -> None:
    arg = (command.args or "").strip()
    if not arg.isdigit():
        await message.reply("用法：/user 用户ID")
        return
    user = await repo.get_user(int(arg))
    if not user:
        await message.reply(texts.USER_NOT_FOUND)
        return
    orders = await repo.list_orders_by_user(user["tg_id"], 5)
    tickets = await repo.list_tickets(None, 200)
    ticket_lines = [f"#{t['id']} {t['status']}" for t in tickets if t["user_id"] == user["tg_id"]]
    text = (
        "<b>👤 用户档案</b>\n\n"
        f"ID：<code>{user['tg_id']}</code>\n"
        f"名字：{esc(user['first_name'])}\n"
        f"用户名：@{esc(user['username']) if user['username'] else '无'}\n"
        f"注册：{local_str(user['created_at'], settings.timezone)}\n"
        f"最近活跃：{local_str(user['last_seen_at'], settings.timezone)}\n"
        f"状态：{'🚫 已拉黑' if user['is_blocked'] else '✅ 正常'}\n"
        f"订单：{len(orders)} 笔\n"
        f"工单：{', '.join(ticket_lines) or '无'}"
    )
    await message.reply(text)


@router.message(Command("block"))
async def cmd_block(message: Message, command: CommandObject) -> None:
    arg = (command.args or "").strip()
    if not arg.isdigit():
        await message.reply("用法：/block 用户ID")
        return
    if await repo.get_user(int(arg)) is None:
        await repo.upsert_user(int(arg))
    await repo.set_user_blocked(int(arg), True)
    await message.reply("🚫 已拉黑该用户。")


@router.message(Command("unblock"))
async def cmd_unblock(message: Message, command: CommandObject) -> None:
    arg = (command.args or "").strip()
    if not arg.isdigit():
        await message.reply("用法：/unblock 用户ID")
        return
    await repo.set_user_blocked(int(arg), False)
    await message.reply("✅ 已解除拉黑。")
