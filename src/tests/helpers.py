"""测试共用的更新构造器。"""

from __future__ import annotations

from datetime import datetime

from aiogram.types import Update

ADMIN_ID = 77
USER_ID = 100
GROUP_ID = -100123


def _ts() -> int:
    return int(datetime.now().timestamp())


def msg_update(update_id: int, chat_id: int, text: str, user_id: int = USER_ID,
               chat_type: str = "private", message_id: int = 1) -> Update:
    chat: dict = {"id": chat_id, "type": chat_type}
    if chat_type != "private":
        chat["title"] = "Test Group"
    return Update.model_validate({
        "update_id": update_id,
        "message": {
            "message_id": message_id,
            "date": _ts(),
            "chat": chat,
            "from": {"id": user_id, "is_bot": False, "first_name": f"U{user_id}", "username": f"u{user_id}"},
            "text": text,
        },
    })


def cb_update(update_id: int, chat_id: int, data: str, user_id: int = USER_ID,
              message_id: int = 50, chat_type: str = "private") -> Update:
    chat: dict = {"id": chat_id, "type": chat_type}
    if chat_type != "private":
        chat["title"] = "Test Group"
    return Update.model_validate({
        "update_id": update_id,
        "callback_query": {
            "id": f"cb{update_id}",
            "from": {"id": user_id, "is_bot": False, "first_name": f"U{user_id}", "username": f"u{user_id}"},
            "chat_instance": "1",
            "data": data,
            "message": {
                "message_id": message_id,
                "date": _ts(),
                "chat": chat,
                "text": "panel",
            },
        },
    })


def join_update(update_id: int, chat_id: int, user_id: int) -> Update:
    user = {"id": user_id, "is_bot": False, "first_name": "Newbie", "username": "newbie"}
    return Update.model_validate({
        "update_id": update_id,
        "chat_member": {
            "chat": {"id": chat_id, "type": "supergroup", "title": "Test Group"},
            "from": {"id": ADMIN_ID, "is_bot": False, "first_name": "Admin"},
            "date": _ts(),
            "old_chat_member": {"status": "left", "user": user},
            "new_chat_member": {"status": "member", "user": user},
        },
    })


def texts_to(session, chat_id: int) -> list[str]:
    return [text for cid, text in session.sent if cid == chat_id]
