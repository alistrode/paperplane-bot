"""群管理命令与设置面板。"""

from __future__ import annotations

import re
from dataclasses import dataclass

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command, CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from app import keyboards, texts
from app.db import repo
from app.filters import ChatAdmin
from app.services import chats, moderation
from app.services.permissions import bot_rights, is_chat_admin
from app.utils.formatting import esc, mention
from app.utils.time import parse_duration

router = Router(name="group.admin")
ADMIN = ChatAdmin()

TOGGLES = {
    "welcome": "welcome_enabled",
    "captcha": "captcha_enabled",
    "antilink": "antilink_enabled",
    "antiflood": "antiflood_enabled",
}
SHORT_FIELDS = {
    "welcome": "welcome_enabled",
    "captcha": "captcha_enabled",
    "antilink": "antilink_enabled",
    "antiflood": "antiflood_enabled",
}
ON = {"on", "1", "开", "开启", "true", "yes"}
OFF = {"off", "0", "关", "关闭", "false", "no"}


class GroupEdit(StatesGroup):
    waiting = State()


@dataclass
class Target:
    id: int
    name: str
    is_bot: bool = False


def _args(message: Message) -> str:
    return (message.text or "").partition(" ")[2].strip()


def parse_target(message: Message, args: str) -> tuple[Target | None, str]:
    reply = message.reply_to_message
    if reply and reply.from_user:
        user = reply.from_user
        return Target(user.id, mention(user.id, user.full_name), user.is_bot), args
    parts = args.split(maxsplit=1)
    if parts and re.fullmatch(r"-?\d{4,}", parts[0]):
        rest = parts[1] if len(parts) > 1 else ""
        return Target(int(parts[0]), f"<code>{parts[0]}</code>"), rest
    return None, args


def _admin_label(message: Message) -> str:
    return mention(message.from_user.id, message.from_user.full_name)


async def _guard(bot: Bot, message: Message, target: Target) -> bool:
    if target.is_bot:
        await message.reply("不能对机器人执行这个操作。")
        return False
    if await is_chat_admin(bot, message.chat.id, target.id):
        await message.reply(texts.ADMIN_EXEMPT)
        return False
    return True


async def _need_rights(bot: Bot, message: Message) -> bool:
    rights = await bot_rights(bot, message.chat.id)
    if not rights.can_moderate:
        await message.reply(texts.BOT_NO_RIGHTS)
        return False
    return True


async def _done(bot: Bot, message: Message, cfg: dict, action: str, target: Target, reason: str) -> None:
    await moderation.log_action(
        bot, cfg, action, message.chat.title, target.name, _admin_label(message), reason
    )


@router.message(Command("ban"), ADMIN)
async def cmd_ban(message: Message, bot: Bot, chat_cfg: dict) -> None:
    target, rest = parse_target(message, _args(message))
    if not target:
        await message.reply(texts.TARGET_REQUIRED)
        return
    if not await _need_rights(bot, message) or not await _guard(bot, message, target):
        return
    ok = await moderation.ban(bot, message.chat.id, target.id)
    await message.reply(texts.ACTION_OK.format(detail=f"已封禁 {target.name}") if ok else texts.ACTION_FAIL.format(detail="权限不足"))
    if ok:
        await _done(bot, message, chat_cfg, "封禁成员", target, rest)


@router.message(Command("unban"), ADMIN)
async def cmd_unban(message: Message, bot: Bot, chat_cfg: dict) -> None:
    args = _args(message)
    match = re.match(r"(-?\d{4,})", args)
    if not match:
        await message.reply("用法：/unban 用户ID")
        return
    target = Target(int(match.group(1)), f"<code>{match.group(1)}</code>")
    ok = await moderation.unban(bot, message.chat.id, target.id)
    await message.reply(texts.ACTION_OK.format(detail="已解封") if ok else texts.ACTION_FAIL.format(detail="对方未被封禁"))
    if ok:
        await _done(bot, message, chat_cfg, "解除封禁", target, "")


@router.message(Command("kick"), ADMIN)
async def cmd_kick(message: Message, bot: Bot, chat_cfg: dict) -> None:
    target, rest = parse_target(message, _args(message))
    if not target:
        await message.reply(texts.TARGET_REQUIRED)
        return
    if not await _need_rights(bot, message) or not await _guard(bot, message, target):
        return
    ok = await moderation.kick(bot, message.chat.id, target.id)
    await message.reply(texts.ACTION_OK.format(detail=f"已移出 {target.name}") if ok else texts.ACTION_FAIL.format(detail="权限不足"))
    if ok:
        await _done(bot, message, chat_cfg, "移出成员", target, rest)


@router.message(Command("mute"), ADMIN)
async def cmd_mute(message: Message, bot: Bot, chat_cfg: dict) -> None:
    target, rest = parse_target(message, _args(message))
    if not target:
        await message.reply(texts.TARGET_REQUIRED)
        return
    if not await _need_rights(bot, message) or not await _guard(bot, message, target):
        return
    minutes = int(chat_cfg.get("mute_minutes") or 60)
    reason = rest
    if rest:
        first = rest.split(maxsplit=1)[0]
        delta = parse_duration(first)
        if delta:
            minutes = max(1, int(delta.total_seconds() // 60))
            reason = rest[len(first):].strip()
    ok = await moderation.mute(bot, message.chat.id, target.id, minutes, reason)
    detail = f"已禁言 {target.name} {minutes} 分钟"
    await message.reply(texts.ACTION_OK.format(detail=detail) if ok else texts.ACTION_FAIL.format(detail="权限不足"))
    if ok:
        await _done(bot, message, chat_cfg, f"禁言 {minutes} 分钟", target, reason)


@router.message(Command("unmute"), ADMIN)
async def cmd_unmute(message: Message, bot: Bot, chat_cfg: dict) -> None:
    target, _ = parse_target(message, _args(message))
    if not target:
        await message.reply(texts.TARGET_REQUIRED)
        return
    ok = await moderation.unmute(bot, message.chat.id, target.id)
    await message.reply(texts.ACTION_OK.format(detail=f"已解除 {target.name} 的禁言") if ok else texts.ACTION_FAIL.format(detail="权限不足"))
    if ok:
        await _done(bot, message, chat_cfg, "解除禁言", target, "")


@router.message(Command("warn"), ADMIN)
async def cmd_warn(message: Message, bot: Bot, chat_cfg: dict) -> None:
    target, reason = parse_target(message, _args(message))
    if not target:
        await message.reply(texts.TARGET_REQUIRED)
        return
    user = message.reply_to_message.from_user if message.reply_to_message else None
    if user is None:
        await message.reply("请回复该用户的消息再 /warn，这样才能记录警告。")
        return
    count, action = await moderation.warn_user(bot, chat_cfg, message.chat.id, user, reason, message.from_user.id)
    limit = chat_cfg["warn_limit"]
    await message.reply(texts.WARN_ADDED.format(user=target.name, count=count, limit=limit, reason=esc(reason or "未填写")))
    if action:
        await message.answer(texts.WARN_PUNISH.format(user=target.name, limit=limit, action=action))


@router.message(Command("warns"), ADMIN)
async def cmd_warns(message: Message) -> None:
    target, _ = parse_target(message, _args(message))
    user = message.reply_to_message.from_user if message.reply_to_message else None
    if not target or not user:
        await message.reply("请回复该用户的消息。")
        return
    rows = await repo.list_warns(message.chat.id, target.id)
    if not rows:
        await message.reply(texts.NO_WARNS.format(user=target.name))
        return
    items = "\n".join(f"{i}. {esc(r['reason'] or '未填写')}" for i, r in enumerate(rows, 1))
    await message.reply(texts.WARNS_LIST.format(user=target.name, count=len(rows), items=items))


@router.message(Command("unwarn"), ADMIN)
async def cmd_unwarn(message: Message, bot: Bot, chat_cfg: dict) -> None:
    target, _ = parse_target(message, _args(message))
    if not target:
        await message.reply(texts.TARGET_REQUIRED)
        return
    removed = await repo.remove_last_warn(message.chat.id, target.id)
    await message.reply("✅ 已撤销一次警告。" if removed else "对方没有可撤销的警告。")
    if removed:
        await _done(bot, message, chat_cfg, "撤销警告", target, "")


@router.message(Command("resetwarns"), ADMIN)
async def cmd_resetwarns(message: Message, bot: Bot, chat_cfg: dict) -> None:
    target, _ = parse_target(message, _args(message))
    if not target:
        await message.reply(texts.TARGET_REQUIRED)
        return
    count = await repo.clear_warns(message.chat.id, target.id)
    await message.reply(f"✅ 已清空 {count} 条警告。")
    await _done(bot, message, chat_cfg, "清空警告", target, "")


@router.message(Command("pin"), ADMIN)
async def cmd_pin(message: Message, bot: Bot) -> None:
    reply = message.reply_to_message
    if not reply:
        await message.reply("请回复要置顶的消息。")
        return
    try:
        await bot.pin_chat_message(message.chat.id, reply.message_id, disable_notification=False)
        await message.reply("📌 已置顶。")
    except TelegramAPIError as exc:
        await message.reply(f"置顶失败：{esc(exc.message)}")


@router.message(Command("unpin"), ADMIN)
async def cmd_unpin(message: Message, bot: Bot) -> None:
    try:
        if message.reply_to_message:
            await bot.unpin_chat_message(message.chat.id, message.reply_to_message.message_id)
        else:
            await bot.unpin_chat_message(message.chat.id)
        await message.reply("📌 已取消置顶。")
    except TelegramAPIError as exc:
        await message.reply(f"取消失败：{esc(exc.message)}")


@router.message(Command("del"), ADMIN)
async def cmd_del(message: Message) -> None:
    if not message.reply_to_message:
        await message.reply("请回复要删除的消息。")
        return
    await moderation.delete_safe(message.reply_to_message)
    await moderation.delete_safe(message)


@router.message(Command("purge"), ADMIN)
async def cmd_purge(message: Message, bot: Bot) -> None:
    reply = message.reply_to_message
    if not reply:
        await message.reply("请回复要开始清理的那条消息。")
        return
    ids = list(range(reply.message_id, message.message_id + 1))[:100]
    try:
        await bot.delete_messages(message.chat.id, ids)
    except TelegramAPIError:
        for mid in ids:
            try:
                await bot.delete_message(message.chat.id, mid)
            except TelegramAPIError:
                continue


@router.message(Command(*TOGGLES.keys()), ADMIN)
async def cmd_toggle(message: Message, command: CommandObject, chat_cfg: dict, bot: Bot) -> None:
    field = TOGGLES[command.command]
    arg = (command.args or "").strip().lower()
    if arg not in ON | OFF:
        current = "开启" if chat_cfg.get(field) else "关闭"
        await message.reply(f"用法：/{command.command} on|off\n当前：{current}")
        return
    value = arg in ON
    if value and field in {"captcha_enabled", "antilink_enabled"}:
        rights = await bot_rights(bot, message.chat.id)
        if not rights.can_moderate:
            await message.reply(texts.BOT_NO_RIGHTS)
            return
    await repo.update_chat(message.chat.id, **{field: int(value)})
    chats.invalidate(message.chat.id)
    await message.reply(f"✅ {command.command} 已{'开启' if value else '关闭'}。")


@router.message(Command("setwelcome"), ADMIN)
async def cmd_setwelcome(message: Message, command: CommandObject) -> None:
    text = (command.args or "").strip()
    await repo.update_chat(message.chat.id, welcome_text=text or None, welcome_enabled=1)
    chats.invalidate(message.chat.id)
    await message.reply("✅ 欢迎语已更新。" if text else "✅ 已恢复默认欢迎语。")


@router.message(Command("setrules"), ADMIN)
async def cmd_setrules(message: Message, command: CommandObject) -> None:
    text = (command.args or "").strip()
    if not text:
        await message.reply("用法：/setrules 群规内容（支持 HTML）")
        return
    await repo.update_chat(message.chat.id, rules_text=text)
    chats.invalidate(message.chat.id)
    await message.reply("✅ 群规已更新。发 /rules 查看。")


@router.message(Command("setwarnlimit"), ADMIN)
async def cmd_setwarnlimit(message: Message, command: CommandObject, chat_cfg: dict) -> None:
    arg = (command.args or "").strip()
    if not arg.isdigit() or not 1 <= int(arg) <= 10:
        await message.reply("用法：/setwarnlimit 1-10")
        return
    await repo.update_chat(message.chat.id, warn_limit=int(arg))
    chats.invalidate(message.chat.id)
    await message.reply(f"✅ 警告上限设为 {int(arg)} 次。")


@router.message(Command("setmutetime"), ADMIN)
async def cmd_setmutetime(message: Message, command: CommandObject) -> None:
    arg = (command.args or "").strip()
    if not arg.isdigit() or not 1 <= int(arg) <= 10080:
        await message.reply("用法：/setmutetime 分钟数（1-10080）")
        return
    await repo.update_chat(message.chat.id, mute_minutes=int(arg))
    chats.invalidate(message.chat.id)
    await message.reply(f"✅ 默认禁言时长设为 {int(arg)} 分钟。")


@router.message(Command("setflood"), ADMIN)
async def cmd_setflood(message: Message, command: CommandObject) -> None:
    parts = (command.args or "").split()
    if len(parts) != 2 or not all(p.isdigit() for p in parts):
        await message.reply("用法：/setflood 条数 秒数，例如 /setflood 8 10")
        return
    limit, window = int(parts[0]), int(parts[1])
    if not (2 <= limit <= 50 and 2 <= window <= 300):
        await message.reply("范围：条数 2-50，秒数 2-300。")
        return
    await repo.update_chat(message.chat.id, antiflood_limit=limit, antiflood_window=window)
    chats.invalidate(message.chat.id)
    await message.reply(f"✅ 防刷屏规则：{window} 秒内超过 {limit} 条即处理。")


@router.message(Command("setlog"), ADMIN)
async def cmd_setlog(message: Message, command: CommandObject) -> None:
    arg = (command.args or "").strip()
    if arg.lower() in {"off", "0", "关"}:
        await repo.update_chat(message.chat.id, log_chat_id=None)
        chats.invalidate(message.chat.id)
        await message.reply("✅ 已关闭本群日志。")
        return
    if not re.fullmatch(r"-?\d{4,}", arg):
        await message.reply("用法：/setlog -1001234567890，或 /setlog off")
        return
    await repo.update_chat(message.chat.id, log_chat_id=int(arg))
    chats.invalidate(message.chat.id)
    await message.reply("✅ 日志频道已设置，记得把我拉进去并给发消息权限。")


@router.message(Command("addword"), ADMIN)
async def cmd_addword(message: Message, command: CommandObject) -> None:
    word = (command.args or "").strip().lower()
    if not word or len(word) > 50:
        await message.reply("用法：/addword 违禁词（50 字以内）")
        return
    ok = await repo.add_word(message.chat.id, word)
    chats.invalidate_words(message.chat.id)
    await message.reply(f"✅ 已添加违禁词：{esc(word)}" if ok else "这个词已经在列表里了。")


@router.message(Command("delword"), ADMIN)
async def cmd_delword(message: Message, command: CommandObject) -> None:
    word = (command.args or "").strip().lower()
    ok = await repo.remove_word(message.chat.id, word)
    chats.invalidate_words(message.chat.id)
    await message.reply("✅ 已删除。" if ok else "列表里没有这个词。")


@router.message(Command("words"), ADMIN)
async def cmd_words(message: Message) -> None:
    rows = await repo.list_words(message.chat.id)
    if not rows:
        await message.reply("本群还没有违禁词。用 /addword 添加。")
        return
    listing = "、".join(f"<code>{esc(r['word'])}</code>" for r in rows[:100])
    await message.reply(f"<b>🚫 违禁词（{len(rows)}）</b>\n{listing}")


async def _panel(chat_id: int) -> tuple[str, object]:
    cfg = await chats.get_chat(chat_id)
    words = await repo.list_words(chat_id)
    return (
        texts.settings_panel(cfg, cfg.get("title") or "本群", len(words)),
        keyboards.settings_panel(chat_id),
    )


@router.message(Command("settings"), ADMIN)
async def cmd_settings(message: Message) -> None:
    text, kb = await _panel(message.chat.id)
    await message.reply(text, reply_markup=kb)


@router.callback_query(F.data.startswith("gset:"), ADMIN)
async def cb_settings(cb: CallbackQuery, state: FSMContext, bot: Bot) -> None:
    parts = (cb.data or "").split(":")
    if len(parts) < 3:
        await cb.answer("参数错误")
        return

    if parts[1] == "text" and len(parts) == 4:
        chat_id, field = int(parts[2]), parts[3]
        if field not in {"welcome_text", "rules_text"}:
            await cb.answer("未知字段")
            return
        await state.set_state(GroupEdit.waiting)
        await state.update_data(chat_id=chat_id, field=field)
        hint = "欢迎语" if field == "welcome_text" else "群规"
        await cb.message.answer(
            f"请发送新的{hint}（支持 HTML，用 /cancel 取消）。\n"
            "欢迎语可用占位符：{name} {chat} {id} {count}"
        )
        await cb.answer("等待输入")
        return

    action = parts[1]
    if action in {"words", "log", "refresh", "close"}:
        chat_id = int(parts[2])
        if action == "close":
            try:
                await cb.message.delete()
            except TelegramAPIError:
                pass
            await cb.answer("已关闭")
            return
        if action == "refresh":
            text, kb = await _panel(chat_id)
            try:
                await cb.message.edit_text(text, reply_markup=kb)
            except TelegramAPIError:
                pass
            await cb.answer("已刷新")
            return
        if action == "words":
            rows = await repo.list_words(chat_id)
            listing = "、".join(esc(r["word"]) for r in rows) or "（空）"
            await cb.message.answer(
                f"<b>🚫 违禁词（{len(rows)}）</b>\n{listing}\n\n用 /addword 词 添加，/delword 词 删除。"
            )
            await cb.answer()
            return
        if action == "log":
            await state.set_state(GroupEdit.waiting)
            await state.update_data(chat_id=chat_id, field="log_chat_id")
            await cb.message.answer("发送日志频道 ID（-100 开头），或发 off 关闭。")
            await cb.answer()
            return

    if len(parts) == 3:
        chat_id = int(parts[1])
        field = SHORT_FIELDS.get(parts[2])
        if not field:
            await cb.answer("未知字段")
            return
        cfg = await chats.get_chat(chat_id)
        value = not bool(cfg.get(field))
        if value and field in {"captcha_enabled", "antilink_enabled"}:
            rights = await bot_rights(bot, chat_id)
            if not rights.can_moderate:
                await cb.answer(texts.BOT_NO_RIGHTS, show_alert=True)
                return
        await repo.update_chat(chat_id, **{field: int(value)})
        chats.invalidate(chat_id)
        text, kb = await _panel(chat_id)
        try:
            await cb.message.edit_text(text, reply_markup=kb)
        except TelegramAPIError:
            pass
        await cb.answer("已更新")
        return

    await cb.answer("参数错误")


@router.message(Command("cancel"), ADMIN)
async def cmd_cancel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.reply("已取消当前操作。")


@router.message(GroupEdit.waiting, F.text, ADMIN)
async def got_edit(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    chat_id = int(data.get("chat_id") or message.chat.id)
    field = data.get("field") or ""
    value = (message.text or "").strip()
    await state.clear()

    if field == "log_chat_id":
        if value.lower() in {"off", "0", "关"}:
            await repo.update_chat(chat_id, log_chat_id=None)
        elif re.fullmatch(r"-?\d{4,}", value):
            await repo.update_chat(chat_id, log_chat_id=int(value))
        else:
            await message.reply("格式不对：需要 -100 开头的频道 ID，或 off。")
            return
    elif field in {"welcome_text", "rules_text"}:
        await repo.update_chat(chat_id, **{field: value or None})
    else:
        await message.reply("未知字段。")
        return

    chats.invalidate(chat_id)
    await message.reply(texts.SETTINGS_SAVED)
