"""自定义过滤器。"""

from __future__ import annotations

from aiogram.filters import BaseFilter
from aiogram.types import CallbackQuery, ChatMemberUpdated, Message

from app.config import settings
from app.services.permissions import is_chat_admin


def _event_chat_id(event: Message | CallbackQuery | ChatMemberUpdated) -> int | None:
    if isinstance(event, Message):
        return event.chat.id
    if isinstance(event, CallbackQuery):
        return event.message.chat.id if isinstance(event.message, Message) else None
    return event.chat.id


class IsSuperAdmin(BaseFilter):
    async def __call__(self, event: Message | CallbackQuery) -> bool:
        user = getattr(event, "from_user", None)
        return bool(user) and settings.is_admin(user.id)


class ChatAdmin(BaseFilter):
    """群管理员（或超级管理员），消息与回调查询通用。"""

    async def __call__(self, event: Message | CallbackQuery, bot) -> bool:
        user = getattr(event, "from_user", None)
        chat_id = _event_chat_id(event)
        if not user or chat_id is None:
            return False
        return await is_chat_admin(bot, chat_id, user.id)
