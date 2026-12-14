"""工单流转：用户 <-> 客服会话。"""

from __future__ import annotations

from typing import Any

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.types import InlineKeyboardMarkup, Message, User as TgUser

from app.config import settings
from app.db import repo
from app.keyboards import ticket_admin_actions, ticket_user_actions
from app.texts import TICKET_STAFF_HEADER, TICKET_STAFF_REPLY, TICKET_USER_REPLY
from app.utils.formatting import esc, mention, truncate


def staff_chat_id() -> int | None:
    return settings.support_chat


async def notify_staff(bot: Bot, text: str, kb: InlineKeyboardMarkup | None = None) -> int | None:
    target = staff_chat_id()
    if target is None:
        return None
    try:
        message = await bot.send_message(target, text, reply_markup=kb)
        return message.message_id
    except TelegramAPIError:
        return None


async def _attach(bot: Bot, ticket_id: int, message: Message | None, text: str) -> None:
    if message is None:
        return
    last = await repo.last_ticket_message(ticket_id)
    if last:
        await repo.attach_relay(last["id"], message.chat.id, message.message_id)


async def open_notice(bot: Bot, ticket: dict[str, Any], user: TgUser, text: str) -> None:
    header = TICKET_STAFF_HEADER.format(
        ticket_id=ticket["id"], user=mention(user.id, user.full_name)
    )
    body = f"{header}\n{esc(truncate(text, 1500))}"
    target = staff_chat_id()
    if target is None:
        return
    try:
        message = await bot.send_message(target, body, reply_markup=ticket_admin_actions(ticket["id"]))
    except TelegramAPIError:
        return
    await _attach(bot, ticket["id"], message, body)


async def relay_to_staff(bot: Bot, ticket: dict[str, Any], user: TgUser, text: str) -> bool:
    body = TICKET_USER_REPLY.format(ticket_id=ticket["id"], text=esc(truncate(text, 1500)))
    target = staff_chat_id()
    if target is None:
        return False
    try:
        message = await bot.send_message(target, body, reply_markup=ticket_admin_actions(ticket["id"]))
    except TelegramAPIError:
        return False
    await _attach(bot, ticket["id"], message, body)
    return True


async def relay_to_user(bot: Bot, ticket: dict[str, Any], text: str) -> bool:
    body = TICKET_STAFF_REPLY.format(ticket_id=ticket["id"], text=esc(truncate(text, 3000)))
    try:
        await bot.send_message(ticket["user_id"], body, reply_markup=ticket_user_actions(ticket["id"]))
        return True
    except TelegramAPIError:
        return False


async def close_and_notify(bot: Bot, ticket: dict[str, Any], by_user: bool = False) -> None:
    await repo.close_ticket(ticket["id"])
    if not by_user:
        try:
            await bot.send_message(ticket["user_id"], f"✅ 工单 #{ticket['id']} 已被客服关闭。")
        except TelegramAPIError:
            pass
