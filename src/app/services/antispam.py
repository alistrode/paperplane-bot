"""反垃圾判定：链接、频道转发、违禁词、刷屏。"""

from __future__ import annotations

import re
from typing import Any

from aiogram.types import Message

from app.utils.ratelimit import limiter

LINK_RE = re.compile(
    r"(https?://|www\.|t\.me/|telegram\.me/|tg://|discord\.gg/)", re.IGNORECASE
)
INVISIBLE_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2060\ufeff]")
FLOOD_PREFIX = "flood"


def normalize(text: str) -> str:
    return INVISIBLE_RE.sub("", text or "").lower()


def content_text(message: Message) -> str:
    return message.text or message.caption or ""


def has_link(message: Message) -> bool:
    text = content_text(message)
    if LINK_RE.search(text):
        return True
    for entity in (message.entities or []) + (message.caption_entities or []):
        if entity.type in {"url", "text_link"}:
            return True
    return False


def from_channel(message: Message) -> bool:
    sender = message.sender_chat
    if sender is not None and sender.type == "channel":
        return True
    return bool(message.forward_from_chat and message.forward_from_chat.type == "channel")


def find_word(message: Message, words: list[dict[str, Any]]) -> dict[str, Any] | None:
    text = normalize(content_text(message))
    if not text:
        return None
    for row in words:
        if row["word"] and row["word"] in text:
            return row
    return None


def is_flood(chat_id: int, user_id: int, limit: int, window: int) -> bool:
    limit = max(2, int(limit))
    window = max(1, int(window))
    return not limiter.allow(
        f"{FLOOD_PREFIX}:{chat_id}:{user_id}", rate=limit / window, burst=limit
    )
