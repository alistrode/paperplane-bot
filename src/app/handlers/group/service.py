from __future__ import annotations

from aiogram import Bot, F, Router
from aiogram.enums import ChatMemberStatus
from aiogram.exceptions import TelegramAPIError
from aiogram.types import CallbackQuery, ChatMemberUpdated

from app import texts
from app.db import repo
from app.services import captcha, chats
from app.services.moderation import log_action
from app.services.permissions import bot_rights
from app.texts import WELCOME_DEFAULT
from app.utils.formatting import esc, mention, render

router = Router(name="group.service")

JOINED = {ChatMemberStatus.MEMBER, ChatMemberStatus.RESTRICTED, ChatMemberStatus.ADMINISTRATOR}
ABSENT = {ChatMemberStatus.LEFT, ChatMemberStatus.KICKED}


async def _welcome(bot: Bot, cfg: dict, chat_title: str | None, user) -> None:
    template = cfg.get("welcome_text") or WELCOME_DEFAULT
    try:
        count = await bot.get_chat_member_count(cfg["tg_id"])
    except TelegramAPIError:
        count = 0
    text = render(template, chat=chat_title or "本群", id=user.id, count=count)
    text = text.replace("{name}", mention(user.id, user.full_name))
    try:
        await bot.send_message(cfg["tg_id"], text)
    except TelegramAPIError:
        pass


@router.my_chat_member()
async def on_bot_membership(event: ChatMemberUpdated, bot: Bot) -> None:
    if event.chat.type not in {"group", "supergroup"}:
        return
    old = event.old_chat_member.status
    new = event.new_chat_member.status
    if new in ABSENT:
        await repo.set_chat_active(event.chat.id, False)
        chats.invalidate(event.chat.id)
        return

    await repo.upsert_chat(event.chat.id, event.chat.title, event.chat.type)
    chats.invalidate(event.chat.id)

    if old in ABSENT and new in JOINED:
        try:
            await bot.send_message(event.chat.id, texts.GROUP_ADDED.format(chat=esc(event.chat.title)))
        except TelegramAPIError:
            pass


@router.chat_member()
async def on_member_change(event: ChatMemberUpdated, bot: Bot) -> None:
    old = event.old_chat_member.status
    new = event.new_chat_member.status
    if old not in ABSENT or new not in JOINED:
        return

    user = event.new_chat_member.user
    me = await bot.me()
    if user.id == me.id:
        return

    cfg = await chats.get_chat(event.chat.id, event.chat.title, event.chat.type)

    if user.is_bot:
        rights = await bot_rights(bot, event.chat.id)
        if rights.can_restrict:
            try:
                await bot.ban_chat_member(event.chat.id, user.id)
                await bot.unban_chat_member(event.chat.id, user.id, only_if_banned=True)
            except TelegramAPIError:
                pass
            await log_action(
                bot, cfg, "自动拦截机器人", event.chat.title,
                mention(user.id, user.full_name), "系统", "anti-bot",
            )
        return

    if cfg.get("captcha_enabled"):
        ok = await captcha.issue(bot, cfg, event.chat.title, user)
        if ok:
            return
    await _welcome(bot, cfg, event.chat.title, user)


@router.callback_query(F.data.startswith("cap:"))
async def on_captcha(cb: CallbackQuery, bot: Bot) -> None:
    parts = (cb.data or "").split(":")
    if len(parts) != 4:
        await cb.answer("参数错误")
        return
    chat_id, user_id, answer = int(parts[1]), int(parts[2]), parts[3]
    if cb.from_user.id != user_id:
        await cb.answer("这道题不是给你的 😄", show_alert=True)
        return

    ok = await captcha.solve(bot, chat_id, user_id, answer)
    if not ok:
        await cb.answer(captcha.wrong_answer_text(), show_alert=True)
        return

    try:
        await cb.message.delete()
    except TelegramAPIError:
        pass
    title = cb.message.chat.title if cb.message and cb.message.chat else None
    await bot.send_message(chat_id, captcha.success_text(cb.from_user.first_name, title))
    await cb.answer("验证通过")
