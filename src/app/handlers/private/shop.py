from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from app import keyboards, texts
from app.db import repo
from app.handlers.common import answer_cb, safe_edit
from app.services import shop

router = Router(name="private.shop")
PER_PAGE = 5


async def shop_page(page: int) -> tuple[str, object]:
    products = await repo.list_products()
    if not products:
        return texts.SHOP_EMPTY, keyboards.back_menu()
    pages = max(1, (len(products) + PER_PAGE - 1) // PER_PAGE)
    page = max(0, min(page, pages - 1))
    chunk = products[page * PER_PAGE:(page + 1) * PER_PAGE]
    stocks = {p["id"]: int(p.get("stock") or 0) for p in chunk}
    return (
        texts.SHOP_HEADER.format(page=page + 1, pages=pages),
        keyboards.shop_page(chunk, stocks, page, pages),
    )


@router.message(Command("shop"))
async def cmd_shop(message: Message) -> None:
    text, kb = await shop_page(0)
    await message.answer(text, reply_markup=kb)


@router.callback_query(F.data.startswith("shop:page:"))
async def cb_page(cb: CallbackQuery) -> None:
    try:
        page = int(cb.data.rsplit(":", 1)[1])
    except (ValueError, IndexError):
        page = 0
    text, kb = await shop_page(page)
    await safe_edit(cb, text, kb)
    await answer_cb(cb, "")


@router.callback_query(F.data.startswith("shop:view:"))
async def cb_view(cb: CallbackQuery) -> None:
    pid = int(cb.data.rsplit(":", 1)[1])
    product = await repo.get_product(pid)
    if not product or not product["is_active"]:
        await answer_cb(cb, "商品已下架。", alert=True)
        return
    stock = await shop.stock(pid)
    await safe_edit(cb, texts.product_card(product, stock), keyboards.product_view(product, stock))
    await answer_cb(cb, "")


@router.callback_query(F.data.startswith("shop:qty:"))
async def cb_qty(cb: CallbackQuery) -> None:
    pid = int(cb.data.rsplit(":", 1)[1])
    product = await repo.get_product(pid)
    if not product or not product["is_active"]:
        await answer_cb(cb, "商品已下架。", alert=True)
        return
    stock = await shop.stock(pid)
    if stock <= 0:
        await answer_cb(cb, "已经售罄了，联系客服预约补货。", alert=True)
        return
    await safe_edit(cb, texts.QTY_PROMPT.format(stock=stock), keyboards.qty_picker(pid, stock))
    await answer_cb(cb, "")


@router.callback_query(F.data.startswith("shop:buy:"))
async def cb_buy(cb: CallbackQuery, bot) -> None:
    parts = cb.data.split(":")
    if len(parts) != 4:
        await answer_cb(cb, "参数错误。", alert=True)
        return
    pid, qty = int(parts[2]), int(parts[3])
    product = await repo.get_product(pid)
    if not product or not product["is_active"]:
        await answer_cb(cb, "商品已下架。", alert=True)
        return

    order, error = await shop.create_order(cb.from_user.id, product, qty)
    if error or order is None:
        await answer_cb(cb, error or "下单失败，请稍后再试。", alert=True)
        return

    instructions = await shop.payment_instructions()
    await safe_edit(
        cb,
        texts.payment_page(order, product["title"], instructions),
        keyboards.payment_actions(order),
    )
    await answer_cb(cb, "订单已创建")
    await shop.notify_new_order(bot, order, product, cb.from_user)
