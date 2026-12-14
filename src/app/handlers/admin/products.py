"""商品与卡密管理。"""

from __future__ import annotations

import re

from aiogram import F, Router
from aiogram.filters import Command, CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from app import keyboards
from app.config import settings
from app.db import repo
from app.filters import IsSuperAdmin
from app.handlers.common import answer_cb, safe_edit
from app.utils.formatting import esc, money

router = Router(name="admin.products")
router.message.filter(F.chat.type == "private", IsSuperAdmin())
router.callback_query.filter(F.message.chat.type == "private", IsSuperAdmin())

PER_PAGE = 5


class ProductForm(StatesGroup):
    code = State()
    title = State()
    price = State()
    description = State()


class KeyForm(StatesGroup):
    code = State()
    keys = State()


def product_text(product: dict, stock: int) -> str:
    return (
        f"<b>{esc(product['title'])}</b> · <code>{esc(product['code'])}</code>\n\n"
        f"{esc(product.get('description') or '暂无介绍')}\n\n"
        f"💵 单价：{money(product['price_cents'], product['currency'])}\n"
        f"📦 库存：{stock} 件\n"
        f"状态：{'✅ 上架中' if product['is_active'] else '⏸ 已下架'}\n"
        f"交付说明：{esc(product.get('delivery_note') or '无')}"
    )


async def _stock_map(products: list[dict]) -> dict[int, int]:
    return {p["id"]: int(p.get("stock") or 0) for p in products}


async def show_products(target: Message | CallbackQuery, page: int = 0) -> None:
    products = await repo.list_products(active_only=False)
    if not products:
        text = "还没有商品。发 /addproduct 创建。"
        if isinstance(target, CallbackQuery):
            await safe_edit(target, text, keyboards.admin_panel())
            await answer_cb(target, "")
        else:
            await target.answer(text)
        return
    pages = max(1, (len(products) + PER_PAGE - 1) // PER_PAGE)
    page = max(0, min(page, pages - 1))
    chunk = products[page * PER_PAGE:(page + 1) * PER_PAGE]
    stocks = await _stock_map(chunk)
    kb = keyboards.products_admin(chunk, stocks, page, pages)
    text = f"<b>🛒 商品管理</b> · 第 {page + 1}/{pages} 页"
    if isinstance(target, CallbackQuery):
        await safe_edit(target, text, kb)
        await answer_cb(target, "")
    else:
        await target.answer(text, reply_markup=kb)


@router.message(Command("products"))
async def cmd_products(message: Message) -> None:
    await show_products(message, 0)


@router.callback_query(F.data == "admin:products")
async def cb_products(cb: CallbackQuery) -> None:
    await show_products(cb, 0)


@router.callback_query(F.data.startswith("aprod:page:"))
async def cb_page(cb: CallbackQuery) -> None:
    try:
        page = int(cb.data.rsplit(":", 1)[1])
    except ValueError:
        page = 0
    await show_products(cb, page)


@router.callback_query(F.data.startswith("aprod:view:"))
async def cb_view(cb: CallbackQuery) -> None:
    product_id = int(cb.data.rsplit(":", 1)[1])
    product = await repo.get_product(product_id)
    if not product:
        await answer_cb(cb, "商品不存在。", alert=True)
        return
    stock = await repo.count_keys(product_id)
    await safe_edit(cb, product_text(product, stock), keyboards.product_admin_view(product))
    await answer_cb(cb, "")


@router.callback_query(F.data.startswith("aprod:toggle:"))
async def cb_toggle(cb: CallbackQuery) -> None:
    product_id = int(cb.data.rsplit(":", 1)[1])
    product = await repo.get_product(product_id)
    if not product:
        await answer_cb(cb, "商品不存在。", alert=True)
        return
    await repo.update_product(product_id, is_active=0 if product["is_active"] else 1)
    product = await repo.get_product(product_id)
    stock = await repo.count_keys(product_id)
    await safe_edit(cb, product_text(product, stock), keyboards.product_admin_view(product))
    await answer_cb(cb, "已更新")


@router.callback_query(F.data.startswith("aprod:del:"))
async def cb_del(cb: CallbackQuery) -> None:
    product_id = int(cb.data.rsplit(":", 1)[1])
    product = await repo.get_product(product_id)
    if not product:
        await answer_cb(cb, "商品不存在。", alert=True)
        return
    stock = await repo.count_keys(product_id)
    await safe_edit(
        cb,
        f"确定删除 <b>{esc(product['title'])}</b>？\n未售出的 {stock} 条卡密会一起删除，已售卡密保留。",
        keyboards.confirm_kb("aprod:del_yes", product_id, back=f"aprod:view:{product_id}"),
    )
    await answer_cb(cb, "")


@router.callback_query(F.data.startswith("aprod:del_yes:"))
async def cb_del_yes(cb: CallbackQuery) -> None:
    product_id = int(cb.data.rsplit(":", 1)[1])
    await repo.delete_product(product_id)
    await show_products(cb, 0)
    await answer_cb(cb, "已删除")


@router.callback_query(F.data.startswith("aprod:keys:"))
async def cb_keys(cb: CallbackQuery) -> None:
    product_id = int(cb.data.rsplit(":", 1)[1])
    product = await repo.get_product(product_id)
    if not product:
        await answer_cb(cb, "商品不存在。", alert=True)
        return
    stock = await repo.count_keys(product_id)
    rows = await repo.list_keys(product_id, available_only=True, limit=10)
    listing = "\n".join(f"<code>{esc(r['secret'])}</code>" for r in rows) or "（库存为空）"
    await safe_edit(
        cb,
        f"🔑 <b>{esc(product['title'])}</b> 库存 {stock} 条\n\n{listing}\n\n"
        f"补货：/addkeys {esc(product['code'])}",
        keyboards.product_admin_view(product),
    )
    await answer_cb(cb, "")


@router.callback_query(F.data == "aprod:add")
async def cb_add(cb: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(ProductForm.code)
    await cb.message.answer("输入商品编码（小写字母/数字/下划线，如 vip_month）：")
    await answer_cb(cb, "")


@router.message(Command("addproduct"))
async def cmd_addproduct(message: Message, state: FSMContext) -> None:
    await state.set_state(ProductForm.code)
    await message.answer(
        "分步创建商品。\n\n第 1 步：输入商品编码（小写字母/数字/下划线）：\n发 /cancel 取消。"
    )


@router.message(ProductForm.code, F.text)
async def got_code(message: Message, state: FSMContext) -> None:
    code = (message.text or "").strip().lower()
    if not re.fullmatch(r"[a-z0-9_-]{2,24}", code):
        await message.reply("编码只能用 2-24 位小写字母、数字、下划线或短横线。")
        return
    if await repo.get_product_by_code(code):
        await message.reply("这个编码已存在，换一个。")
        return
    await state.update_data(code=code)
    await state.set_state(ProductForm.title)
    await message.reply("第 2 步：输入商品名称。")


@router.message(ProductForm.title, F.text)
async def got_title(message: Message, state: FSMContext) -> None:
    title = (message.text or "").strip()
    if not 1 <= len(title) <= 60:
        await message.reply("名称 1-60 字。")
        return
    await state.update_data(title=title)
    await state.set_state(ProductForm.price)
    await message.reply("第 3 步：输入单价（元，例如 9.9）：")


@router.message(ProductForm.price, F.text)
async def got_price(message: Message, state: FSMContext) -> None:
    raw = (message.text or "").strip().replace("¥", "").replace("元", "")
    try:
        price = float(raw)
    except ValueError:
        await message.reply("价格要是数字，例如 9.9")
        return
    if not 0 <= price <= 1_000_000:
        await message.reply("价格范围 0 - 1000000。")
        return
    await state.update_data(price_cents=int(round(price * 100)))
    await state.set_state(ProductForm.description)
    await message.reply("第 4 步：输入商品介绍（可发 - 跳过）。")


@router.message(ProductForm.description, F.text)
async def got_description(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    description = "" if (message.text or "").strip() == "-" else (message.text or "").strip()
    try:
        product = await repo.create_product(
            data["code"], data["title"], description, int(data["price_cents"]), settings.currency
        )
    except Exception:  # noqa: BLE001
        await state.clear()
        await message.reply("创建失败，编码可能已被占用。")
        return
    await state.clear()
    await message.reply(
        f"✅ 商品已创建：<b>{esc(product['title'])}</b>（<code>{esc(product['code'])}</code>）\n"
        f"用 /addkeys {esc(product['code'])} 导入卡密。"
    )


@router.message(Command("delproduct"))
async def cmd_delproduct(message: Message, command: CommandObject) -> None:
    code = (command.args or "").strip()
    product = await repo.get_product_by_code(code)
    if not product:
        await message.reply("找不到这个商品。")
        return
    await repo.delete_product(product["id"])
    await message.reply(f"🗑 已删除 {esc(product['title'])}。")


@router.message(Command("addkeys"))
async def cmd_addkeys(message: Message, command: CommandObject, state: FSMContext) -> None:
    code = (command.args or "").strip()
    if code:
        product = await repo.get_product_by_code(code)
        if not product:
            await message.reply("找不到这个商品。")
            return
        await state.set_state(KeyForm.keys)
        await state.update_data(product_id=product["id"])
        await message.reply(f"把 <b>{esc(product['title'])}</b> 的卡密发来，一行一条。")
        return
    await state.set_state(KeyForm.code)
    await message.reply("第 1 步：输入商品编码。")


@router.message(KeyForm.code, F.text)
async def keys_code(message: Message, state: FSMContext) -> None:
    product = await repo.get_product_by_code((message.text or "").strip())
    if not product:
        await message.reply("找不到这个商品，重新输入编码。")
        return
    await state.update_data(product_id=product["id"])
    await state.set_state(KeyForm.keys)
    await message.reply(f"把 <b>{esc(product['title'])}</b> 的卡密发来，一行一条。")


@router.message(KeyForm.keys, F.text)
async def keys_values(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    product_id = int(data["product_id"])
    secrets_list = [line.strip() for line in (message.text or "").splitlines() if line.strip()]
    if not secrets_list:
        await message.reply("没有读到卡密，重新发一次。")
        return
    added = await repo.add_keys(product_id, secrets_list)
    await state.clear()
    product = await repo.get_product(product_id) or {"title": "商品"}
    stock = await repo.count_keys(product_id)
    await message.reply(
        f"✅ 已导入 {added} 条（提交 {len(secrets_list)} 条，重复自动忽略）。\n"
        f"<b>{esc(product['title'])}</b> 当前库存 {stock} 条。"
    )
