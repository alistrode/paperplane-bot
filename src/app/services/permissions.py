"""权限判断：群管理员 / 机器人自身权限，带短 TTL 缓存。"""

from __future__ import annotations

import time
from dataclasses import dataclass

from aiogram import Bot
from aiogram.enums import ChatMemberStatus
from aiogram.exceptions import TelegramAPIError

from app.config import settings

_ADMIN_STATUSES = {ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.CREATOR}
_admin_cache: dict[tuple[int, int], tuple[float, bool]] = {}


async def is_chat_admin(bot: Bot, chat_id: int, user_id: int, ttl: float = 180.0) -> bool:
    if settings.is_admin(user_id):
        return True
    key = (chat_id, user_id)
    now = time.monotonic()
    hit = _admin_cache.get(key)
    if hit and now - hit[0] < ttl:
        return hit[1]
    try:
        member = await bot.get_chat_member(chat_id, user_id)
        ok = member.status in _ADMIN_STATUSES
    except TelegramAPIError:
        ok = False
    _admin_cache[key] = (now, ok)
    return ok


def forget(chat_id: int | None = None, user_id: int | None = None) -> None:
    if chat_id is None:
        _admin_cache.clear()
        return
    if user_id is None:
        for key in [k for k in _admin_cache if k[0] == chat_id]:
            _admin_cache.pop(key, None)
    else:
        _admin_cache.pop((chat_id, user_id), None)


@dataclass(frozen=True)
class BotRights:
    can_delete: bool
    can_restrict: bool
    can_pin: bool

    @property
    def can_moderate(self) -> bool:
        return self.can_delete and self.can_restrict


_rights_cache: dict[int, tuple[float, BotRights]] = {}


async def bot_rights(bot: Bot, chat_id: int, ttl: float = 300.0) -> BotRights:
    now = time.monotonic()
    hit = _rights_cache.get(chat_id)
    if hit and now - hit[0] < ttl:
        return hit[1]
    try:
        me = await bot.me()
        member = await bot.get_chat_member(chat_id, me.id)
        if member.status == ChatMemberStatus.CREATOR:
            rights = BotRights(True, True, True)
        else:
            rights = BotRights(
                can_delete=bool(getattr(member, "can_delete_messages", False)),
                can_restrict=bool(getattr(member, "can_restrict_members", False)),
                can_pin=bool(getattr(member, "can_pin_messages", False)),
            )
    except TelegramAPIError:
        rights = BotRights(False, False, False)
    _rights_cache[chat_id] = (now, rights)
    return rights


def forget_bot_rights(chat_id: int | None = None) -> None:
    if chat_id is None:
        _rights_cache.clear()
    else:
        _rights_cache.pop(chat_id, None)
