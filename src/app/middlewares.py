"""全局中间件：用户落库 / 封禁拦截 / 私聊限流 / 群配置注入。"""

from __future__ import annotations

from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject

from app.config import settings
from app.db import repo
from app.services import chats
from app.utils.ratelimit import limiter


class UserMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user = data.get("event_from_user")
        if user is None or user.is_bot:
            return await handler(event, data)
        row = await repo.upsert_user(user.id, user.username, user.first_name, user.last_name)
        if row.get("is_blocked") and not settings.is_admin(user.id):
            if isinstance(event, CallbackQuery):
                await event.answer("账号已被限制，请联系客服。", show_alert=True)
            return None
        data["user_row"] = row
        return await handler(event, data)


class ThrottleMiddleware(BaseMiddleware):
    """只限制私聊，避免影响群内正常发言（群聊另有防刷屏）。"""

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user = data.get("event_from_user")
        if user is None or user.is_bot or settings.is_admin(user.id):
            return await handler(event, data)

        if isinstance(event, CallbackQuery):
            chat = event.message.chat if isinstance(event.message, Message) else None
            if chat is not None and chat.type != "private":
                return await handler(event, data)
            if not limiter.allow(f"cb:{user.id}", rate=2.0, burst=10):
                await event.answer("操作太快了，缓一秒再点。")
                return None
        elif isinstance(event, Message):
            if event.chat.type != "private":
                return await handler(event, data)
            if not limiter.allow(f"msg:{user.id}", rate=1.5, burst=8):
                return None
        return await handler(event, data)


class ChatContextMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        if isinstance(event, Message) and event.chat.type in {"group", "supergroup"}:
            data["chat_cfg"] = await chats.get_chat(event.chat.id, event.chat.title, event.chat.type)
        return await handler(event, data)


def register_middlewares(dp) -> None:
    for observer in (dp.message, dp.callback_query):
        observer.outer_middleware(UserMiddleware())
    dp.message.middleware(ThrottleMiddleware())
    dp.callback_query.middleware(ThrottleMiddleware())
    dp.message.middleware(ChatContextMiddleware())
