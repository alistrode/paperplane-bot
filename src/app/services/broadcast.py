"""群发引擎：串行发送 + 限速 + 429 重试，避免把账号打进小黑屋。"""

from __future__ import annotations

import asyncio
from typing import Any, Awaitable, Callable

from aiogram import Bot
from aiogram.exceptions import (
    TelegramAPIError,
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramRetryAfter,
)

from app.config import settings
from app.db import repo

ProgressCb = Callable[[int, int, int], Awaitable[None]]


async def _send(bot: Bot, chat_id: int, text: str, kind: str) -> str:
    for attempt in range(2):
        try:
            await bot.send_message(chat_id, text)
            return "ok"
        except TelegramRetryAfter as exc:
            await asyncio.sleep(float(exc.retry_after) + 0.5)
        except TelegramForbiddenError:
            if kind == "user":
                await repo.set_user_blocked(chat_id, True)
            else:
                await repo.set_chat_active(chat_id, False)
            return "blocked"
        except TelegramBadRequest:
            return "fail"
        except TelegramAPIError:
            if attempt:
                return "fail"
            await asyncio.sleep(0.5)
    return "fail"


async def run(
    bot: Bot,
    target: str,
    text: str,
    admin_id: int = 0,
    on_progress: ProgressCb | None = None,
    record: bool = True,
) -> dict[str, Any]:
    if target not in {"users", "groups"}:
        raise ValueError("target 只能是 users 或 groups")

    chats: list[dict[str, Any]] = []
    if target == "users":
        total = await repo.count_users()
    else:
        chats = await repo.list_active_chats()
        total = len(chats)

    broadcast_id = await repo.create_broadcast(admin_id, target, text, total) if record else 0
    sent = failed = 0
    processed = 0

    try:
        if target == "users":
            async for user in repo.iter_users():
                status = await _send(bot, user["tg_id"], text, "user")
                sent += status == "ok"
                failed += status != "ok"
                processed += 1
                await asyncio.sleep(settings.broadcast_delay)
                if on_progress and processed % 20 == 0:
                    await on_progress(sent, failed, total)
        else:
            for chat in chats:
                status = await _send(bot, chat["tg_id"], text, "group")
                sent += status == "ok"
                failed += status != "ok"
                processed += 1
                await asyncio.sleep(settings.broadcast_delay)
                if on_progress and processed % 20 == 0:
                    await on_progress(sent, failed, total)
    except asyncio.CancelledError:
        if record:
            await repo.finish_broadcast(broadcast_id, sent, failed, status="cancelled")
        raise

    if on_progress:
        await on_progress(sent, failed, total)
    if record:
        await repo.finish_broadcast(broadcast_id, sent, failed)
    return {"broadcast_id": broadcast_id, "total": total, "sent": sent, "failed": failed}
