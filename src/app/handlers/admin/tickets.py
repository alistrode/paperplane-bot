"""工单处理（超级管理员，私聊与客服群都可用）。"""

from __future__ import annotations

from aiogram import Bot, F, Router
from aiogram.filters import Command, CommandObject, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from app import keyboards, texts
from app.config import settings
from app.db import repo
from app.filters import IsSuperAdmin
from app.handlers.common import answer_cb, safe_edit
from app.services import tickets
from app.utils.formatting import esc, mention, truncate
from app.utils.time import local_str

router = Router(name="admin.tickets")
router.message.filter(IsSuperAdmin())
router.callback_query.filter(IsSuperAdmin())


class TicketReplyForm(StatesGroup):
    waiting = State()


async def _ticket_text(ticket: dict) -> str:
    messages = await repo.list_ticket_messages(ticket["id"], 20)
    user = await repo.get_user(ticket["user_id"])
    lines = []
    for msg in messages:
        who = "🛡 客服" if msg["is_staff"] else "👤 用户"
        lines.append(f"{who}：{esc(truncate(msg['text'], 300))}")
    return (
        f"<b>🎫 工单 #{ticket['id']}</b> · {texts.TICKET_STATUS.get(ticket['status'], ticket['status'])}\n"
        f"用户：{mention(ticket['user_id'], (user or {}).get('first_name') or '用户')}"
        f"（<code>{ticket['user_id']}</code>）\n"
        f"主题：{esc(ticket['subject'] or '-')}\n"
        f"创建：{local_str(ticket['created_at'], settings.timezone)}\n\n"
        + "\n".join(lines)
    )


async def _list_tickets(target: Message | CallbackQuery) -> None:
    rows = await repo.list_tickets("open", 10)
    if not rows:
        text = "🎫 当前没有待处理工单。"
        kb = keyboards.admin_panel()
        if isinstance(target, CallbackQuery):
            await safe_edit(target, text, kb)
            await answer_cb(target, "")
        else:
            await target.answer(text, reply_markup=kb)
        return
    lines = []
    for t in rows:
        name = t.get("first_name") or t.get("username") or str(t["user_id"])
        lines.append(f"#{t['id']} · {esc(name)} · {esc(truncate(t['subject'] or '-', 30))}")
    text = "<b>🎫 待处理工单</b>\n\n" + "\n".join(lines) + "\n\n用 /ticket 编号 查看，/reply 编号 内容 回复。"
    kb = keyboards.admin_panel()
    if isinstance(target, CallbackQuery):
        await safe_edit(target, text, kb)
        await answer_cb(target, "")
    else:
        await target.answer(text, reply_markup=kb)


@router.message(Command("tickets"))
async def cmd_tickets(message: Message) -> None:
    await _list_tickets(message)


@router.callback_query(F.data == "admin:tickets")
async def cb_tickets(cb: CallbackQuery) -> None:
    await _list_tickets(cb)


@router.message(Command("ticket"))
async def cmd_ticket(message: Message, command: CommandObject) -> None:
    arg = (command.args or "").strip()
    if not arg.isdigit():
        await message.reply("用法：/ticket 工单号")
        return
    ticket = await repo.get_ticket(int(arg))
    if not ticket:
        await message.reply("工单不存在。")
        return
    await message.reply(await _ticket_text(ticket), reply_markup=keyboards.ticket_admin_actions(ticket["id"], ticket["status"] == "closed"))


@router.message(Command("reply"))
async def cmd_reply(message: Message, command: CommandObject, bot: Bot) -> None:
    args = (command.args or "").strip()
    ticket_id, _, body = args.partition(" ")
    if ticket_id.isdigit() and body.strip():
        await _send_reply(message, bot, int(ticket_id), body.strip())
        return
    await message.reply("用法：/reply 工单号 回复内容，或直接回复转发的工单消息。")


async def _send_reply(message: Message, bot: Bot, ticket_id: int, body: str) -> None:
    ticket = await repo.get_ticket(ticket_id)
    if not ticket:
        await message.reply("工单不存在。")
        return
    if ticket["status"] == "closed":
        await message.reply("这个工单已关闭，先让用户重开工单。")
        return
    await repo.add_ticket_message(ticket_id, message.from_user.id, body, is_staff=True)
    ok = await tickets.relay_to_user(bot, ticket, body)
    await message.reply("✅ 已发送给用户。" if ok else "⚠️ 用户可能已拉黑机器人，发送失败。")


@router.message(Command("close"))
async def cmd_close(message: Message, command: CommandObject, bot: Bot) -> None:
    arg = (command.args or "").strip()
    if not arg.isdigit():
        await message.reply("用法：/close 工单号")
        return
    ticket = await repo.get_ticket(int(arg))
    if not ticket:
        await message.reply("工单不存在。")
        return
    if ticket["status"] == "closed":
        await message.reply("工单已经是关闭状态。")
        return
    await tickets.close_and_notify(bot, ticket)
    await message.reply(texts.TICKET_CLOSED.format(ticket_id=ticket["id"]))


@router.callback_query(F.data.startswith("ticket:reply:"))
async def cb_reply(cb: CallbackQuery, state: FSMContext) -> None:
    ticket_id = int(cb.data.rsplit(":", 1)[1])
    ticket = await repo.get_ticket(ticket_id)
    if not ticket:
        await answer_cb(cb, "工单不存在。", alert=True)
        return
    if ticket["status"] == "closed":
        await answer_cb(cb, "工单已关闭。", alert=True)
        return
    await state.set_state(TicketReplyForm.waiting)
    await state.update_data(ticket_id=ticket_id)
    await cb.message.answer(f"请输入给工单 #{ticket_id} 的回复内容（/cancel 取消）。")
    await answer_cb(cb, "等待输入")


@router.message(TicketReplyForm.waiting, F.text)
async def got_reply(message: Message, state: FSMContext, bot: Bot) -> None:
    data = await state.get_data()
    await state.clear()
    ticket_id = int(data.get("ticket_id") or 0)
    await _send_reply(message, bot, ticket_id, (message.text or "").strip())


@router.message(Command("cancel"), StateFilter("*"))
async def cmd_cancel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.reply("已取消。")


@router.message(F.reply_to_message, F.text, ~F.text.startswith("/"))
async def reply_to_relay(message: Message, bot: Bot) -> None:
    reply = message.reply_to_message
    if reply is None:
        return
    row = await repo.get_ticket_by_relay(message.chat.id, reply.message_id)
    if not row:
        return
    ticket = await repo.get_ticket(row["ticket_id"])
    if not ticket:
        return
    await _send_reply(message, bot, ticket["id"], (message.text or "").strip())


@router.message(Command("faqs"))
async def cmd_faqs(message: Message) -> None:
    rows = await repo.list_faqs()
    if not rows:
        await message.reply("还没有 FAQ。用 /addfaq 关键词 | 回答 添加。")
        return
    lines = [f"#{r['id']} · <b>{esc(r['keyword'])}</b> → {esc(truncate(r['answer'], 40))}" for r in rows]
    await message.reply("<b>❓ FAQ</b>\n" + "\n".join(lines))


@router.callback_query(F.data == "admin:faqs")
async def cb_faqs(cb: CallbackQuery) -> None:
    rows = await repo.list_faqs()
    text = "还没有 FAQ。" if not rows else "\n".join(
        f"#{r['id']} · <b>{esc(r['keyword'])}</b> → {esc(truncate(r['answer'], 40))}" for r in rows
    )
    await safe_edit(cb, f"<b>❓ FAQ</b>\n\n{text}\n\n/addfaq 关键词 | 回答 · /delfaq 编号", keyboards.admin_panel())
    await answer_cb(cb, "")


@router.message(Command("addfaq"))
async def cmd_addfaq(message: Message, command: CommandObject) -> None:
    args = (command.args or "").strip()
    keyword, sep, answer = args.partition("|")
    if not sep or not keyword.strip() or not answer.strip():
        await message.reply("用法：/addfaq 关键词 | 回答\n例：/addfaq 退款 | 48 小时内联系客服即可。")
        return
    faq_id = await repo.add_faq(keyword.strip(), answer.strip())
    await message.reply(f"✅ FAQ #{faq_id} 已添加。")


@router.message(Command("delfaq"))
async def cmd_delfaq(message: Message, command: CommandObject) -> None:
    arg = (command.args or "").strip()
    if not arg.isdigit():
        await message.reply("用法：/delfaq 编号")
        return
    ok = await repo.delete_faq(int(arg))
    await message.reply("✅ 已删除。" if ok else "找不到这条 FAQ。")
