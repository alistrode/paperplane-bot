"""测试替身：不联网的 Bot Session。"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from aiogram import Bot
from aiogram.client.session.base import BaseSession
from aiogram.methods import (
    AnswerCallbackQuery,
    BanChatMember,
    DeleteMessage,
    DeleteMessages,
    EditMessageText,
    GetChatAdministrators,
    GetChatMember,
    GetChatMemberCount,
    GetMe,
    PinChatMessage,
    RestrictChatMember,
    SendMessage,
    UnbanChatMember,
    UnpinChatMessage,
)
from aiogram.types import (
    ChatMemberAdministrator,
    ChatMemberMember,
    Message,
    User,
)

BOT_ID = 999
TOKEN = "123456789:AAHfake_token_for_tests_1234567890X"


def _admin_member(user_id: int) -> ChatMemberAdministrator:
    return ChatMemberAdministrator(
        status="administrator",
        user=User(id=user_id, is_bot=user_id == BOT_ID, first_name="Admin"),
        can_be_edited=False,
        can_manage_chat=True,
        can_delete_messages=True,
        can_manage_video_chats=True,
        can_restrict_members=True,
        can_promote_members=True,
        can_change_info=True,
        can_invite_users=True,
        can_post_stories=True,
        can_edit_stories=True,
        can_delete_stories=True,
        can_pin_messages=True,
        can_manage_topics=True,
        is_anonymous=False,
    )


class FakeSession(BaseSession):
    def __init__(self, admins: set[int] | None = None) -> None:
        super().__init__()
        self.admins = admins or set()
        self.sent: list[tuple[int, str]] = []
        self.edits: list[tuple[int, str]] = []
        self.actions: list[str] = []
        self._mid = 1000

    async def close(self) -> None:
        return None

    async def stream_content(self, *args: Any, **kwargs: Any):  # pragma: no cover
        yield b""

    def _message(self, chat_id: int, text: str = "") -> Message:
        self._mid += 1
        chat_type = "private" if chat_id > 0 else "supergroup"
        chat: dict[str, Any] = {"id": chat_id, "type": chat_type}
        if chat_type == "supergroup":
            chat["title"] = "Test Group"
        return Message.model_validate({
            "message_id": self._mid,
            "date": int(datetime.now().timestamp()),
            "chat": chat,
            "text": text,
        })

    async def make_request(self, bot: Bot, method, timeout: int | None = None):  # type: ignore[override]
        name = type(method).__name__
        if isinstance(method, SendMessage):
            self.sent.append((method.chat_id, method.text or ""))
            return self._message(method.chat_id, method.text or "")
        if isinstance(method, EditMessageText):
            self.edits.append((method.chat_id, method.text or ""))
            return self._message(method.chat_id, method.text or "")
        if isinstance(method, AnswerCallbackQuery):
            self.actions.append("answer_callback")
            return True
        if isinstance(method, GetMe):
            return User(id=BOT_ID, is_bot=True, first_name="TestBot", username="test_bot")
        if isinstance(method, GetChatMember):
            if method.user_id == BOT_ID or method.user_id in self.admins:
                return _admin_member(method.user_id)
            return ChatMemberMember(
                status="member",
                user=User(id=method.user_id, is_bot=False, first_name="Member"),
            )
        if isinstance(method, GetChatMemberCount):
            return 5
        if isinstance(method, GetChatAdministrators):
            return [_admin_member(BOT_ID)]
        if isinstance(method, (DeleteMessage, DeleteMessages, RestrictChatMember,
                               BanChatMember, UnbanChatMember, PinChatMessage, UnpinChatMessage)):
            self.actions.append(name)
            return True
        self.actions.append(name)
        return True


def make_bot(admins: set[int] | None = None) -> tuple[Bot, FakeSession]:
    session = FakeSession(admins)
    return Bot(token=TOKEN, session=session), session
