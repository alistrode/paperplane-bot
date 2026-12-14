"""APScheduler：定时推送 + 定期清扫。"""

from __future__ import annotations

from functools import partial

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.config import settings
from app.db import repo
from app.services import broadcast, captcha
from app.utils.time import tz

_scheduler: AsyncIOScheduler | None = None


async def _process_pushes(bot: Bot) -> None:
    for push in await repo.due_scheduled():
        target = (push["target"] or "").strip()
        try:
            if target in {"users", "groups"}:
                result = await broadcast.run(bot, target, push["text"], record=False)
                ok = result["failed"] == 0
            else:
                await bot.send_message(int(target), push["text"])
                ok = True
        except (TelegramAPIError, ValueError):
            ok = False
        await repo.mark_scheduled(push["id"], "sent" if ok else "failed")


async def _housekeeping(bot: Bot) -> None:
    await repo.cancel_stale_orders(hours=48)
    await captcha.purge_stale()


def start(bot: Bot) -> AsyncIOScheduler:
    global _scheduler
    _scheduler = AsyncIOScheduler(timezone=tz(settings.timezone))
    _scheduler.add_job(
        partial(_process_pushes, bot), "interval", seconds=30,
        id="scheduled_pushes", max_instances=1, coalesce=True,
    )
    _scheduler.add_job(
        partial(_housekeeping, bot), "interval", minutes=10,
        id="housekeeping", max_instances=1, coalesce=True,
    )
    _scheduler.start()
    return _scheduler


def shutdown() -> None:
    global _scheduler
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
        _scheduler = None
