from aiogram import Bot, F, Router
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from app import keyboards, texts
from app.config import settings
from app.db import repo
from app.handlers.common import answer_cb, safe_edit
from app.services import tickets
from app.utils.formatting import truncate

router = Router(name="private.support")


class SupportForm(StatesGroup):
    message = State()


async def _open_ticket(user_id: int) -> dict | None:
    return await repo.get_open_ticket_for_user(user_id)


@router.message(Command("support", "ticket"))
async def cmd_support(message: Message, state: FSMContext) -> None:
    ticket = await _open_ticket(message.from_user.id)
    if ticket:
        await message.answer(
            texts.TICKET_OPEN.format(ticket_id=ticket["id"]),
            reply_markup=keyboards.ticket_user_actions(ticket["id"]),
        )
        return
    await state.set_state(SupportForm.message)
    await message.answer(texts.TICKET_PROMPT, reply_markup=keyboards.back_menu())


@router.callback_query(F.data == "ticket:new")
async def cb_new(cb: CallbackQuery, state: FSMContext) -> None:
    ticket = await _open_ticket(cb.from_user.id)
    if ticket:
        await safe_edit(
            cb,
            texts.TICKET_OPEN.format(ticket_id=ticket["id"]),
            keyboards.ticket_user_actions(ticket["id"]),
        )
        await answer_cb(cb, "")
        return
    await state.set_state(SupportForm.message)
    await safe_edit(cb, texts.TICKET_PROMPT, keyboards.back_menu())
    await answer_cb(cb, "")


@router.message(SupportForm.message, F.text)
async def got_message(message: Message, state: FSMContext, bot: Bot) -> None:
    text = (message.text or "").strip()
    if len(text) < 4:
        await message.answer("多写几个字吧，方便客服定位问题。")
        return
    ticket = await repo.create_ticket(message.from_user.id, truncate(text, 40), text)
    await tickets.open_notice(bot, ticket, message.from_user, text)
    await state.clear()
    await message.answer(
        texts.TICKET_CREATED.format(ticket_id=ticket["id"]),
        reply_markup=keyboards.ticket_user_actions(ticket["id"]),
    )


@router.message(SupportForm.message)
async def got_non_text(message: Message) -> None:
    await message.answer("请用文字描述问题，图片和文件暂时不支持转达。")


@router.message(Command("closeticket"))
async def cmd_close(message: Message, bot: Bot) -> None:
    ticket = await _open_ticket(message.from_user.id)
    if not ticket:
        await message.answer(texts.TICKET_NONE)
        return
    await tickets.close_and_notify(bot, ticket, by_user=True)
    await message.answer(texts.TICKET_CLOSED.format(ticket_id=ticket["id"]))


@router.message(StateFilter(None), F.text)
async def fallback(message: Message, bot: Bot, user_row: dict) -> None:
    text = (message.text or "").strip()
    if not text or text.startswith("/"):
        return

    faq = await repo.match_faq(text)
    if faq:
        await message.answer(texts.FAQ_ANSWER.format(answer=faq["answer"]))
        return

    ticket = await _open_ticket(message.from_user.id)
    if ticket:
        ok = await tickets.relay_to_staff(bot, ticket, message.from_user, text)
        await message.answer("📨 已转达客服。" if ok else "⚠️ 转达失败，请稍后再试。")
        return

    await message.answer(
        "发 /shop 逛商店，/support 找客服，/help 看全部命令。",
        reply_markup=keyboards.main_menu(settings.is_admin(message.from_user.id)),
    )
