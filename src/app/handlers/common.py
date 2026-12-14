"""通用 handler 工具。"""

from __future__ import annotations

from aiogram.exceptions import TelegramAPIError, TelegramBadRequest
from aiogram.types import CallbackQuery, Message

from app.utils.formatting import esc


async def safe_edit(cb: CallbackQuery, text: str, kb=None) -> None:
    message = cb.message
    if not isinstance(message, Message):
        return
    try:
        await message.edit_text(text, reply_markup=kb)
    except TelegramBadRequest as exc:
        if "message is not modified" in str(exc).lower():
            return
        try:
            await message.answer(text, reply_markup=kb)
        except TelegramAPIError:
            pass


async def safe_delete(message: Message | None) -> None:
    if message is None:
        return
    try:
        await message.delete()
    except TelegramAPIError:
        pass


async def answer_cb(cb: CallbackQuery, text: str, alert: bool = False) -> None:
    try:
        await cb.answer(text, show_alert=alert)
    except TelegramAPIError:
        pass


def full_name(first_name: str | None, username: str | None = None, user_id: int | None = None) -> str:
    name = esc(first_name or username or "用户")
    return f"{name} (<code>{user_id}</code>)" if user_id else name
