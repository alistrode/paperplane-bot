"""全员广播与定时推送。"""

from __future__ import annotations

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command, CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

from app import keyboards
from app.config import settings
from app.db import repo
from app.filters import IsSuperAdmin
from app.handlers.common import answer_cb, safe_edit
from app.services import broadcast as engine
from app.utils.formatting import esc, truncate
from app.utils.time import local_str, now, parse_duration, parse_local_datetime, to_iso

router = Router(name="admin.broadcast")
router.message.filter(F.chat.type == "private", IsSuperAdmin())
router.callback_query.filter(F.message.chat.type == "private", IsSuperAdmin())


class BroadcastForm(StatesGroup):
    target = State()
    text = State()
    confirm = State()


TARGET_LABEL = {"users": "全体私聊用户", "groups": "所有群组"}


def target_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="👥 全体用户", callback_data="bc:target:users")],
        [InlineKeyboardButton(text="💬 所有群组", callback_data="bc:target:groups")],
    ])


@router.message(Command("broadcast"))
async def cmd_broadcast(message: Message, command: CommandObject, state: FSMContext) -> None:
    arg = (command.args or "").strip()
    if arg in TARGET_LABEL:
        await state.update_data(target=arg)
        await state.set_state(BroadcastForm.text)
        await message.answer(f"目标：<b>{TARGET_LABEL[arg]}</b>\n\n发送要群发的内容（支持 HTML）。")
        return
    await state.set_state(BroadcastForm.target)
    await message.answer("📣 选择群发目标：", reply_markup=target_kb())


@router.callback_query(F.data.startswith("bc:target:"))
async def cb_target(cb: CallbackQuery, state: FSMContext) -> None:
    target = cb.data.rsplit(":", 1)[1]
    if target not in TARGET_LABEL:
        await answer_cb(cb, "目标无效")
        return
    await state.update_data(target=target)
    await state.set_state(BroadcastForm.text)
    await safe_edit(cb, f"目标：<b>{TARGET_LABEL[target]}</b>\n\n发送要群发的内容（支持 HTML）。")
    await answer_cb(cb, "")


@router.message(BroadcastForm.target, F.text)
async def got_target(message: Message, state: FSMContext) -> None:
    target = (message.text or "").strip().lower()
    if target not in TARGET_LABEL:
        await message.reply("请点上面的按钮，或直接发 users / groups。")
        return
    await state.update_data(target=target)
    await state.set_state(BroadcastForm.text)
    await message.reply(f"目标：<b>{TARGET_LABEL[target]}</b>\n\n发送要群发的内容。")


@router.message(BroadcastForm.text, F.text)
async def got_text(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    target = data.get("target", "users")
    total = await repo.count_users() if target == "users" else await repo.count_chats()
    await state.update_data(text=message.html_text)
    await state.set_state(BroadcastForm.confirm)
    await message.reply(
        f"<b>📣 群发预览</b>\n目标：{TARGET_LABEL[target]}（约 {total} 个）\n\n{message.html_text}",
        reply_markup=_confirm_kb(),
    )


def _confirm_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🚀 开始发送", callback_data="bc:go")],
        [InlineKeyboardButton(text="✖️ 取消", callback_data="bc:abort")],
    ])


@router.callback_query(F.data == "bc:abort")
async def cb_abort(cb: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await safe_edit(cb, "已取消群发。", keyboards.admin_panel())
    await answer_cb(cb, "")


@router.callback_query(F.data == "bc:go")
async def cb_go(cb: CallbackQuery, state: FSMContext, bot: Bot) -> None:
    data = await state.get_data()
    await state.clear()
    target = data.get("target", "users")
    text = data.get("text", "")
    if not text:
        await answer_cb(cb, "内容为空", alert=True)
        return
    await answer_cb(cb, "开始发送")

    total = await repo.count_users() if target == "users" else await repo.count_chats()

    async def progress(sent: int, failed: int, all_count: int) -> None:
        try:
            await cb.message.edit_text(
                f"📣 群发中… {sent + failed}/{all_count or total}\n✅ {sent} · ❌ {failed}"
            )
        except TelegramAPIError:
            pass

    try:
        result = await engine.run(
            bot, target, text, admin_id=cb.from_user.id, on_progress=progress
        )
    except Exception as exc:  # noqa: BLE001
        await cb.message.answer(f"⚠️ 群发中断：{esc(str(exc))}")
        return

    await cb.message.edit_text(
        f"📣 <b>群发完成</b>\n目标：{TARGET_LABEL.get(target, target)}\n"
        f"总计：{result['total']} · 成功：{result['sent']} · 失败：{result['failed']}",
        reply_markup=keyboards.admin_panel(),
    )


@router.message(Command("push"))
async def cmd_push(message: Message, command: CommandObject) -> None:
    args = (command.args or "").strip()
    target, _, rest = args.partition(" ")
    when, _, body = rest.partition(" ")
    if target not in TARGET_LABEL and not target.lstrip("-").isdigit():
        await message.reply(
            "用法：/push 目标 时间 内容\n"
            "目标：users / groups / 群ID\n"
            "时间：+2h 或 2026-12-11T20:00\n"
            "例：/push users +1h 今晚八点补货"
        )
        return
    if not body.strip():
        await message.reply("内容不能为空。")
        return

    if when.startswith("+"):
        delta = parse_duration(when[1:])
        if not delta:
            await message.reply("时间格式不对，例如 +2h / +30m。")
            return
        run_at = now() + delta
    else:
        run_at = parse_local_datetime(when, settings.timezone)
        if not run_at:
            await message.reply("时间格式不对，例如 2026-12-11T20:00。")
            return
    if run_at <= now():
        await message.reply("时间已经过去了。")
        return

    push_id = await repo.create_scheduled(target, body.strip(), to_iso(run_at))
    await message.reply(
        f"⏰ 已排期 #{push_id}\n目标：{esc(target)}\n时间：{local_str(to_iso(run_at), settings.timezone)}\n"
        f"内容：{esc(truncate(body, 80))}"
    )


@router.message(Command("pushes"))
async def cmd_pushes(message: Message) -> None:
    rows = await repo.list_scheduled(10)
    if not rows:
        await message.reply("没有定时推送。")
        return
    lines = [
        f"#{r['id']} · {r['status']} · {local_str(r['run_at'], settings.timezone)} · {esc(truncate(r['text'], 30))}"
        for r in rows
    ]
    await message.reply("<b>⏰ 定时推送</b>\n" + "\n".join(lines))


@router.message(Command("cancelpush"))
async def cmd_cancelpush(message: Message, command: CommandObject) -> None:
    arg = (command.args or "").strip()
    if not arg.isdigit():
        await message.reply("用法：/cancelpush 编号")
        return
    ok = await repo.cancel_scheduled(int(arg))
    await message.reply("✅ 已取消。" if ok else "找不到待发送的这条推送。")
