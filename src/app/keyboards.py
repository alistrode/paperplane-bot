"""Inline 键盘。callback_data 统一用 '域:动作:参数' 的短字符串。"""

from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from app.utils.formatting import money, truncate


def _kb(rows: list[list[InlineKeyboardButton]]) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=rows)


def _btn(text: str, data: str) -> InlineKeyboardButton:
    return InlineKeyboardButton(text=text, callback_data=data)


def main_menu(is_admin: bool = False) -> InlineKeyboardMarkup:
    rows = [
        [_btn("🛒 商店", "shop:page:0"), _btn("📦 我的订单", "orders:list")],
        [_btn("🔑 我的卡密", "orders:keys"), _btn("🎫 联系客服", "ticket:new")],
        [_btn("❓ 帮助", "menu:help")],
    ]
    if is_admin:
        rows.append([_btn("🛠 管理后台", "admin:panel")])
    return _kb(rows)


def back_menu() -> InlineKeyboardMarkup:
    return _kb([[_btn("🔙 返回主菜单", "menu:main")]])


def shop_page(products: list[dict], stocks: dict[int, int], page: int, pages: int) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for p in products:
        stock = stocks.get(p["id"], 0)
        label = f"{truncate(p['title'], 16)} · {money(p['price_cents'], p['currency'])}"
        if stock <= 0:
            label = "🚫 " + label
        rows.append([_btn(label, f"shop:view:{p['id']}")])
    nav: list[InlineKeyboardButton] = []
    if page > 0:
        nav.append(_btn("◀ 上一页", f"shop:page:{page - 1}"))
    nav.append(_btn(f"{page + 1}/{pages}", "noop"))
    if page < pages - 1:
        nav.append(_btn("下一页 ▶", f"shop:page:{page + 1}"))
    if nav:
        rows.append(nav)
    rows.append([_btn("🔙 主菜单", "menu:main")])
    return _kb(rows)


def product_view(product: dict, stock: int) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    if stock > 0:
        rows.append([_btn("🛒 立即购买", f"shop:qty:{product['id']}")])
    rows.append([_btn("🎫 联系客服", "ticket:new"), _btn("🔙 返回商店", "shop:page:0")])
    return _kb(rows)


def qty_picker(product_id: int, stock: int) -> InlineKeyboardMarkup:
    options = [n for n in (1, 2, 3, 5, 10) if n <= stock][:5] or [1]
    rows = [[_btn(f"×{n}", f"shop:buy:{product_id}:{n}") for n in options]]
    rows.append([_btn("🔙 返回商品", f"shop:view:{product_id}")])
    return _kb(rows)


def payment_actions(order: dict) -> InlineKeyboardMarkup:
    return _kb([
        [_btn("✅ 我已付款", f"order:paid:{order['id']}")],
        [_btn("🎫 联系客服", "ticket:new"), _btn("🚫 取消订单", f"order:cancel:{order['id']}")],
    ])


def orders_list(orders: list[dict], titles: dict[int, str]) -> InlineKeyboardMarkup:
    rows = [
        [_btn(f"{o['order_no']} · {truncate(titles.get(o['product_id'], '商品'), 12)}", f"order:view:{o['id']}")]
        for o in orders
    ]
    rows.append([_btn("🔙 主菜单", "menu:main")])
    return _kb(rows)


def order_view(order: dict) -> InlineKeyboardMarkup:
    rows = []
    if order["status"] == "delivered":
        rows.append([_btn("🔑 重新发送卡密", f"order:keys:{order['id']}")])
    elif order["status"] == "pending":
        rows.append([_btn("✅ 我已付款", f"order:paid:{order['id']}")])
    rows.append([_btn("🎫 联系客服", "ticket:new"), _btn("🔙 返回", "orders:list")])
    return _kb(rows)


def confirm_order(order_id: int) -> InlineKeyboardMarkup:
    return _kb([
        [_btn("✅ 确认收款并发货", f"aorder:confirm:{order_id}")],
        [_btn("📦 补发卡密", f"aorder:deliver:{order_id}"), _btn("🚫 取消订单", f"aorder:cancel:{order_id}")],
    ])


def settings_panel(chat_id: int) -> InlineKeyboardMarkup:
    c = chat_id
    return _kb([
        [_btn("👋 欢迎", f"gset:{c}:welcome"), _btn("🛡 验证", f"gset:{c}:captcha")],
        [_btn("🔗 反链接", f"gset:{c}:antilink"), _btn("🌊 防刷屏", f"gset:{c}:antiflood")],
        [_btn("✏️ 欢迎语", f"gset:text:{c}:welcome_text"), _btn("📜 群规", f"gset:text:{c}:rules_text")],
        [_btn("🚫 违禁词", f"gset:words:{c}"), _btn("📡 日志", f"gset:log:{c}")],
        [_btn("🔄 刷新", f"gset:refresh:{c}"), _btn("✖️ 关闭", f"gset:close:{c}")],
    ])


def admin_panel() -> InlineKeyboardMarkup:
    return _kb([
        [_btn("📊 统计", "admin:stats"), _btn("🧾 待处理订单", "admin:pending")],
        [_btn("🎫 工单", "admin:tickets"), _btn("🛒 商品", "admin:products")],
        [_btn("📣 群发", "admin:broadcast"), _btn("❓ FAQ", "admin:faqs")],
        [_btn("🔄 刷新", "admin:panel")],
    ])


def ticket_admin_actions(ticket_id: int, closed: bool = False) -> InlineKeyboardMarkup:
    if closed:
        return _kb([[_btn("🔒 已关闭", "noop")]])
    return _kb([[
        _btn("💬 回复", f"ticket:reply:{ticket_id}"),
        _btn("🔒 关闭", f"ticket:close:{ticket_id}"),
    ]])


def ticket_user_actions(ticket_id: int) -> InlineKeyboardMarkup:
    return _kb([[_btn("🔒 关闭工单", f"ticket:close:{ticket_id}")]])


def products_admin(products: list[dict], stocks: dict[int, int], page: int, pages: int) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for p in products:
        flag = "✅" if p["is_active"] else "⏸"
        rows.append([_btn(
            f"{flag} {truncate(p['title'], 18)} · 库存 {stocks.get(p['id'], 0)}",
            f"aprod:view:{p['id']}",
        )])
    nav = []
    if page > 0:
        nav.append(_btn("◀", f"aprod:page:{page - 1}"))
    nav.append(_btn(f"{page + 1}/{pages}", "noop"))
    if page < pages - 1:
        nav.append(_btn("▶", f"aprod:page:{page + 1}"))
    if nav:
        rows.append(nav)
    rows.append([_btn("➕ 新增商品", "aprod:add")])
    return _kb(rows)


def product_admin_view(product: dict) -> InlineKeyboardMarkup:
    toggle = "⏸ 下架" if product["is_active"] else "▶️ 上架"
    return _kb([
        [_btn(toggle, f"aprod:toggle:{product['id']}"), _btn("🔑 卡密", f"aprod:keys:{product['id']}")],
        [_btn("🗑 删除商品", f"aprod:del:{product['id']}")],
        [_btn("🔙 商品列表", "admin:products")],
    ])


def pending_orders(orders: list[dict], titles: dict[int, str]) -> InlineKeyboardMarkup:
    rows = [
        [_btn(
            f"{o['order_no']} · {truncate(titles.get(o['product_id'], '商品'), 10)} · {money(o['total_cents'], o['currency'])}",
            f"aorder:manage:{o['id']}",
        )]
        for o in orders
    ]
    rows.append([_btn("🔄 刷新", "admin:pending")])
    return _kb(rows)


def confirm_kb(action: str, value: int, back: str = "admin:panel") -> InlineKeyboardMarkup:
    return _kb([
        [_btn("✅ 确认", f"{action}:yes:{value}"), _btn("❌ 取消", back)],
    ])
