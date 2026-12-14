"""群管理动作：禁言 / 封禁 / 踢出 / 警告 / 日志。"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.types import ChatPermissions, Message
from aiogram.types import User as TgUser

from app.config import settings
from app.db import repo
from app.texts import LOG_ACTION
from app.utils.formatting import esc, mention
from app.utils.time import now

MUTE_PERMISSIONS = ChatPermissions(can_send_messages=False)
FREE_PERMISSIONS = ChatPermissions(
    can_send_messages=True,
    can_send_audios=True,
    can_send_documents=True,
    can_send_photos=True,
    can_send_videos=True,
    can_send_video_notes=True,
    can_send_voice_notes=True,
    can_send_polls=True,
    can_send_other_messages=True,
    can_add_web_page_previews=True,
    can_change_info=False,
    can_invite_users=True,
    can_pin_messages=False,
)


async def delete_safe(message: Message | None, delay: int = 0) -> None:
    if message is None:
        return
    try:
        await message.delete()
    except TelegramAPIError:
        pass


async def send_log(bot: Bot, cfg: dict[str, Any] | None, text: str) -> None:
    target = (cfg or {}).get("log_chat_id") or settings.log_chat
    if not target:
        return
    try:
        await bot.send_message(target, text)
    except TelegramAPIError:
        pass


async def log_action(
    bot: Bot,
    cfg: dict[str, Any] | None,
    action: str,
    chat_title: str | None,
    target: str,
    admin: str,
    reason: str,
) -> None:
    await send_log(bot, cfg, LOG_ACTION.format(
        action=esc(action), chat=esc(chat_title or "-"), target=target,
        admin=admin, reason=esc(reason or "-"),
    ))


async def mute(bot: Bot, chat_id: int, user_id: int, minutes: int, reason: str = "") -> bool:
    until = now() + timedelta(minutes=max(1, minutes))
    try:
        await bot.restrict_chat_member(chat_id, user_id, permissions=MUTE_PERMISSIONS, until_date=until)
        return True
    except TelegramAPIError:
        return False


async def unmute(bot: Bot, chat_id: int, user_id: int) -> bool:
    try:
        await bot.restrict_chat_member(chat_id, user_id, permissions=FREE_PERMISSIONS)
        return True
    except TelegramAPIError:
        return False


async def ban(bot: Bot, chat_id: int, user_id: int, until: datetime | None = None) -> bool:
    try:
        await bot.ban_chat_member(chat_id, user_id, until_date=until)
        return True
    except TelegramAPIError:
        return False


async def kick(bot: Bot, chat_id: int, user_id: int) -> bool:
    if not await ban(bot, chat_id, user_id):
        return False
    try:
        await bot.unban_chat_member(chat_id, user_id, only_if_banned=True)
        return True
    except TelegramAPIError:
        return False


async def unban(bot: Bot, chat_id: int, user_id: int) -> bool:
    try:
        await bot.unban_chat_member(chat_id, user_id, only_if_banned=True)
        return True
    except TelegramAPIError:
        return False


def user_label(user: TgUser | dict[str, Any] | None) -> str:
    if user is None:
        return "该用户"
    if isinstance(user, dict):
        uid = user.get("tg_id") or user.get("id")
        name = user.get("first_name") or user.get("username") or str(uid)
        return mention(uid, name)
    name = user.full_name or user.username or str(user.id)
    return mention(user.id, name)


async def warn_user(
    bot: Bot,
    cfg: dict[str, Any],
    chat_id: int,
    user: TgUser,
    reason: str,
    admin_id: int | None,
) -> tuple[int, str]:
    """记一次警告，达到阈值自动处罚。返回 (当前次数, 处罚动作或空串)。"""
    count = await repo.add_warn(chat_id, user.id, admin_id, reason[:200])
    limit = max(1, int(cfg.get("warn_limit") or 3))
    if count < limit:
        return count, ""
    action = cfg.get("warn_action") or "mute"
    if action == "ban":
        await ban(bot, chat_id, user.id)
    elif action == "kick":
        await kick(bot, chat_id, user.id)
    else:
        action = "mute"
        await mute(bot, chat_id, user.id, int(cfg.get("mute_minutes") or 60))
    await repo.clear_warns(chat_id, user.id)
    await log_action(bot, cfg, f"警告满 {limit} 次 · {action}", cfg.get("title"), user_label(user), "系统", reason)
    return count, action
