from __future__ import annotations

from aiogram import Bot, Router
from aiogram.enums import ChatMemberStatus
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command
from aiogram.types import Message

from app import texts
from app.config import settings
from app.db import repo
from app.services import moderation
from app.utils.formatting import esc, mention

router = Router(name="group.info")


@router.message(Command("id"))
async def cmd_id(message: Message) -> None:
    parts = [f"👤 你的 ID：<code>{message.from_user.id}</code>"]
    if message.chat.type != "private":
        parts.append(f"💬 本群 ID：<code>{message.chat.id}</code>")
    reply = message.reply_to_message
    if reply and reply.from_user:
        parts.append(f"↩️ 对方 ID：<code>{reply.from_user.id}</code>")
    await message.reply("\n".join(parts))


@router.message(Command("rules"))
async def cmd_rules(message: Message, chat_cfg: dict) -> None:
    await message.reply(chat_cfg.get("rules_text") or texts.RULES_DEFAULT)


@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
    await message.reply(texts.HELP_GROUP)


@router.message(Command("admin"))
async def cmd_admins(message: Message, bot: Bot) -> None:
    try:
        admins = await bot.get_chat_administrators(message.chat.id)
    except TelegramAPIError:
        await message.reply("拿不到管理员列表，请确认我还在群里。")
        return
    lines = []
    for member in admins[:30]:
        user = member.user
        if user.is_bot:
            continue
        tag = "👑" if member.status == ChatMemberStatus.CREATOR else "🛡"
        lines.append(f"{tag} {mention(user.id, user.full_name)}")
    await message.reply("<b>本群管理员</b>\n" + ("\n".join(lines) or "暂无"))


@router.message(Command("report"))
async def cmd_report(message: Message, bot: Bot, chat_cfg: dict) -> None:
    target = message.reply_to_message
    reason = (message.text or "").partition(" ")[2].strip()
    if target is None:
        await message.reply("请先回复要举报的那条消息，再发 /report 原因。")
        return
    link = getattr(target, "link", None)
    body = (
        "🚨 <b>群内举报</b>\n\n"
        f"群：{esc(message.chat.title)}\n"
        f"举报人：{mention(message.from_user.id, message.from_user.full_name)}\n"
        f"被举报：{moderation.user_label(target.from_user)}\n"
        f"原因：{esc(reason or '未填写')}"
    )
    if link:
        body += f"\n<a href='{link}'>查看消息</a>"
    await moderation.send_log(bot, chat_cfg, body)
    for admin_id in settings.admins:
        try:
            await bot.send_message(admin_id, body)
        except TelegramAPIError:
            continue
    await message.reply("✅ 已上报管理员。")


@router.message(Command("info"))
async def cmd_info(message: Message, bot: Bot, chat_cfg: dict) -> None:
    reply = message.reply_to_message
    if reply and reply.from_user:
        user = reply.from_user
        try:
            member = await bot.get_chat_member(message.chat.id, user.id)
            status = str(member.status)
        except TelegramAPIError:
            status = "unknown"
        warns = await repo.count_warns(message.chat.id, user.id)
        await message.reply(
            "<b>👤 用户信息</b>\n\n"
            f"名字：{mention(user.id, user.full_name)}\n"
            f"ID：<code>{user.id}</code>\n"
            f"用户名：@{esc(user.username) if user.username else '无'}\n"
            f"群内身份：{status}\n"
            f"警告：{warns} 次"
        )
        return
    if message.from_user:
        warns = await repo.count_warns(message.chat.id, message.from_user.id)
        await message.reply(
            "<b>👤 你的信息</b>\n\n"
            f"ID：<code>{message.from_user.id}</code>\n"
            f"警告：{warns} 次"
        )
