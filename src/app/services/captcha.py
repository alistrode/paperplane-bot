"""入群验证：禁言 + 数字按钮 + 超时踢出。任务句柄登记在内存，重启后由 DB 兜底清理。"""

from __future__ import annotations

import asyncio
import random
from datetime import timedelta

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, User as TgUser

from app.db import repo
from app.services.moderation import kick, log_action, mute, unmute
from app.texts import CAPTCHA, CAPTCHA_FAIL, CAPTCHA_OK, CAPTCHA_TIMEOUT
from app.utils.formatting import esc
from app.utils.time import now, to_iso

_tasks: dict[tuple[int, int], asyncio.Task] = {}


def _keyboard(chat_id: int, user_id: int, answer: int) -> InlineKeyboardMarkup:
    options = [answer]
    while len(options) < 4:
        candidate = answer + random.choice((-2, -1, 1, 2, 3))
        if candidate > 0 and candidate not in options:
            options.append(candidate)
    random.shuffle(options)
    buttons = [
        InlineKeyboardButton(text=str(n), callback_data=f"cap:{chat_id}:{user_id}:{n}")
        for n in options
    ]
    rows = [buttons[:2], buttons[2:]]
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def issue(bot: Bot, cfg: dict, chat_title: str | None, user: TgUser) -> bool:
    chat_id = cfg["tg_id"]
    timeout = max(30, int(cfg.get("captcha_timeout") or 120))
    a = random.randint(2, 9)
    b = random.randint(2, 9)
    answer = a + b
    expires = now() + timedelta(seconds=timeout)

    if not await mute(bot, chat_id, user.id, max(1, timeout // 60 + 1)):
        return False

    try:
        message = await bot.send_message(
            chat_id,
            CAPTCHA.format(name=esc(user.first_name), seconds=timeout, a=a, b=b),
            reply_markup=_keyboard(chat_id, user.id, answer),
            disable_notification=True,
        )
    except TelegramAPIError:
        return False

    await repo.save_captcha(chat_id, user.id, message.message_id, str(answer), to_iso(expires))

    old = _tasks.pop((chat_id, user.id), None)
    if old:
        old.cancel()
    _tasks[(chat_id, user.id)] = asyncio.create_task(
        _expire(bot, cfg, chat_title, user.id, user.first_name, timeout, message.message_id)
    )
    return True


async def solve(bot: Bot, chat_id: int, user_id: int, answer: str) -> bool:
    row = await repo.get_captcha(chat_id, user_id)
    if not row:
        return False
    if str(row["answer"]) != str(answer):
        return False
    await repo.delete_captcha(chat_id, user_id)
    task = _tasks.pop((chat_id, user_id), None)
    if task:
        task.cancel()
    await unmute(bot, chat_id, user_id)
    try:
        await bot.delete_message(chat_id, row["message_id"])
    except TelegramAPIError:
        pass
    return True


async def _expire(
    bot: Bot, cfg: dict, chat_title: str | None, user_id: int, first_name: str,
    timeout: int, message_id: int | None,
) -> None:
    try:
        await asyncio.sleep(timeout + 2)
        row = await repo.get_captcha(cfg["tg_id"], user_id)
        if not row:
            return
        await repo.delete_captcha(cfg["tg_id"], user_id)
        await kick(bot, cfg["tg_id"], user_id)
        if message_id:
            try:
                await bot.delete_message(cfg["tg_id"], message_id)
            except TelegramAPIError:
                pass
        try:
            await bot.send_message(cfg["tg_id"], CAPTCHA_TIMEOUT.format(name=esc(first_name)))
        except TelegramAPIError:
            pass
        await log_action(bot, cfg, "入群验证超时，已移出", chat_title, esc(first_name), "系统", "captcha timeout")
    except asyncio.CancelledError:
        return
    except Exception:  # noqa: BLE001 - 验证任务不允许拖垮轮询
        return
    finally:
        _tasks.pop((cfg["tg_id"], user_id), None)


def cancel_all() -> None:
    for task in _tasks.values():
        task.cancel()
    _tasks.clear()


async def purge_stale() -> int:
    rows = await repo.purge_expired_captchas()
    return len(rows)


def wrong_answer_text() -> str:
    return CAPTCHA_FAIL


def success_text(first_name: str, chat_title: str | None) -> str:
    return CAPTCHA_OK.format(name=esc(first_name), chat=esc(chat_title or "本群"))
