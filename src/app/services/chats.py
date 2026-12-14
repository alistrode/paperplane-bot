"""群配置内存缓存，减少每条消息一次 SELECT。"""

from __future__ import annotations

import time
from typing import Any

from app.db import repo

_TTL = 60.0
_chat_cache: dict[int, tuple[float, dict[str, Any]]] = {}
_words_cache: dict[int, tuple[float, list[dict[str, Any]]]] = {}


async def get_chat(chat_id: int, title: str | None = None, chat_type: str | None = None) -> dict[str, Any]:
    now = time.monotonic()
    hit = _chat_cache.get(chat_id)
    if hit and now - hit[0] < _TTL:
        return hit[1]
    cfg = await repo.get_chat(chat_id)
    if cfg is None:
        cfg = await repo.upsert_chat(chat_id, title, chat_type or "supergroup")
    elif title and cfg.get("title") != title:
        await repo.update_chat(chat_id, title=title)
        cfg["title"] = title
    _chat_cache[chat_id] = (now, cfg)
    return cfg


def invalidate(chat_id: int) -> None:
    _chat_cache.pop(chat_id, None)


async def get_words(chat_id: int) -> list[dict[str, Any]]:
    now = time.monotonic()
    hit = _words_cache.get(chat_id)
    if hit and now - hit[0] < _TTL:
        return hit[1]
    words = await repo.list_words(chat_id)
    _words_cache[chat_id] = (now, words)
    return words


def invalidate_words(chat_id: int) -> None:
    _words_cache.pop(chat_id, None)


def clear() -> None:
    _chat_cache.clear()
    _words_cache.clear()
