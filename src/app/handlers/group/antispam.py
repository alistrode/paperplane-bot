"""群消息守卫：违禁词 / 链接 / 频道转发 / 刷屏。"""

from __future__ import annotations

import asyncio

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.types import Message

from app import texts
from app.services import antispam, chats, moderation
from app.services.permissions import bot_rights, is_chat_admin
from app.utils.formatting import esc, mention

router = Router(name="group.antispam")


async def _notice(message: Message, text: str, delay: int = 8) -> None:
    try:
        sent = await message.answer(text)
    except TelegramAPIError:
        return

    async def _remove() -> None:
        await asyncio.sleep(delay)
        try:
            await sent.delete()
        except TelegramAPIError:
            pass

    asyncio.create_task(_remove())


async def _punish(bot: Bot, cfg: dict, message: Message, action: str, reason: str) -> None:
    user = message.from_user
    if user is None:
        return
    if action == "warn":
        await moderation.warn_user(bot, cfg, message.chat.id, user, reason, None)
    elif action == "mute":
        await moderation.mute(bot, message.chat.id, user.id, int(cfg.get("mute_minutes") or 60), reason)
    elif action == "ban":
        await moderation.ban(bot, message.chat.id, user.id)


@router.message(F.chat.type.in_({"group", "supergroup"}))
async def guard(message: Message, bot: Bot, chat_cfg: dict) -> None:
    user = message.from_user
    if user is None or user.is_bot or message.is_automatic_forward:
        return
    text_content = message.text or message.caption or ""
    if not text_content or text_content.startswith("/"):
        return
    if await is_chat_admin(bot, message.chat.id, user.id):
        return

    rights = await bot_rights(bot, message.chat.id)
    if not rights.can_delete:
        return

    label = mention(user.id, user.full_name)

    words = await chats.get_words(message.chat.id)
    hit = antispam.find_word(message, words)
    if hit:
        await moderation.delete_safe(message)
        await _punish(bot, chat_cfg, message, hit["action"], f"违禁词：{hit['word']}")
        await _notice(message, texts.WORD_BLOCKED.format(user=label, word=esc(hit["word"])))
        await moderation.log_action(
            bot, chat_cfg, "违禁词拦截", message.chat.title, label, "系统", hit["word"]
        )
        return

    if chat_cfg.get("antilink_enabled") and (antispam.has_link(message) or antispam.from_channel(message)):
        await moderation.delete_safe(message)
        await _punish(bot, chat_cfg, message, "warn", "发送违规链接")
        await _notice(message, texts.LINK_BLOCKED.format(user=label))
        await moderation.log_action(
            bot, chat_cfg, "链接拦截", message.chat.title, label, "系统",
            "频道转发" if antispam.from_channel(message) else "外链",
        )
        return

    if chat_cfg.get("antiflood_enabled") and antispam.is_flood(
        message.chat.id,
        user.id,
        int(chat_cfg.get("antiflood_limit") or 10),
        int(chat_cfg.get("antiflood_window") or 10),
    ):
        await moderation.delete_safe(message)
        action = chat_cfg.get("antiflood_action") or "mute"
        await _punish(bot, chat_cfg, message, action, "刷屏")
        await _notice(message, texts.FLOOD.format(user=label))
        await moderation.log_action(
            bot, chat_cfg, "刷屏处理", message.chat.title, label, "系统",
            f"{chat_cfg.get('antiflood_limit')} 条 / {chat_cfg.get('antiflood_window')} 秒",
        )
