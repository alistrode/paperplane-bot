from aiogram import F, Router
from aiogram.filters import Command, CommandObject, CommandStart, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from app import keyboards, texts
from app.config import settings
from app.db import repo
from app.handlers.common import answer_cb, safe_edit
from app.services import shop
from app.utils.formatting import esc

router = Router(name="private.start")


def _menu_kb(user_id: int):
    return keyboards.main_menu(settings.is_admin(user_id))


@router.message(CommandStart())
async def cmd_start(
    message: Message, command: CommandObject, state: FSMContext, user_row: dict
) -> None:
    await state.clear()
    payload = (command.args or "").strip()
    user_id = message.from_user.id

    if payload.startswith("buy_"):
        product = await repo.get_product_by_code(payload[4:])
        if product and product["is_active"]:
            stock = await shop.stock(product["id"])
            await message.answer(
                texts.product_card(product, stock),
                reply_markup=keyboards.product_view(product, stock),
            )
            return

    await message.answer(
        texts.START.format(name=esc(user_row.get("first_name") or "朋友"), bot=esc(texts.BOT_NAME)),
        reply_markup=_menu_kb(user_id),
    )


@router.message(Command("menu"))
async def cmd_menu(message: Message) -> None:
    await message.answer("主菜单：", reply_markup=_menu_kb(message.from_user.id))


@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
    await message.answer(texts.HELP_PRIVATE, reply_markup=_menu_kb(message.from_user.id))


@router.message(Command("id"))
async def cmd_id(message: Message) -> None:
    await message.answer(f"🆔 你的数字 ID：<code>{message.from_user.id}</code>")


@router.message(Command("cancel"), StateFilter("*"))
async def cmd_cancel(message: Message, state: FSMContext) -> None:
    current = await state.get_state()
    await state.clear()
    await message.answer("已取消当前操作。" if current else "当前没有进行中的操作。")


@router.callback_query(F.data == "menu:main")
async def cb_menu(cb: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await safe_edit(cb, "主菜单：", _menu_kb(cb.from_user.id))
    await answer_cb(cb, "")


@router.callback_query(F.data == "menu:help")
async def cb_help(cb: CallbackQuery) -> None:
    await safe_edit(cb, texts.HELP_PRIVATE, keyboards.back_menu())
    await answer_cb(cb, "")


@router.callback_query(F.data == "noop")
async def cb_noop(cb: CallbackQuery) -> None:
    await answer_cb(cb, "")
