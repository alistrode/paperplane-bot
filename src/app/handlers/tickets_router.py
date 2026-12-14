"""工单关闭：用户与客服共用同一个按钮。"""

from __future__ import annotations

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.types import CallbackQuery

from app.config import settings
from app.db import repo
from app.handlers.common import answer_cb
from app.services import tickets

router = Router(name="tickets.shared")


@router.callback_query(F.data.startswith("ticket:close:"))
async def cb_close(cb: CallbackQuery, bot: Bot) -> None:
    try:
        ticket_id = int(cb.data.rsplit(":", 1)[1])
    except (ValueError, IndexError):
        await answer_cb(cb, "参数错误")
        return

    ticket = await repo.get_ticket(ticket_id)
    if not ticket:
        await answer_cb(cb, "工单不存在。", alert=True)
        return

    is_staff = settings.is_admin(cb.from_user.id)
    is_owner = ticket["user_id"] == cb.from_user.id
    if not (is_staff or is_owner):
        await answer_cb(cb, "这不是你的工单。", alert=True)
        return
    if ticket["status"] == "closed":
        await answer_cb(cb, "工单已经关闭了。")
        return

    await tickets.close_and_notify(bot, ticket, by_user=is_owner and not is_staff)
    try:
        await cb.message.edit_reply_markup(reply_markup=None)
    except TelegramAPIError:
        pass
    await answer_cb(cb, "已关闭")
