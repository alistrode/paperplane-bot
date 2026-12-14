"""全部对外文案。HTML 解析模式，用户内容一律先 esc()。"""

from __future__ import annotations

from app.utils.formatting import esc, money, truncate

BOT_NAME = "纸飞机 · PaperPlane"

START = (
    "👋 <b>你好，{name}！</b>\n\n"
    "我是 <b>{bot}</b>。\n\n"
    "🛒 <b>自助商店</b> · 选商品、下单、付款后自动发卡\n"
    "🎫 <b>人工客服</b> · 提工单，客服直接在纸飞机里回你\n"
    "📦 <b>订单中心</b> · 查订单、补发卡密\n\n"
    "点下面的按钮开始，或者直接发 /shop。"
)

MENU_HINT = "主菜单："

HELP_PRIVATE = (
    "<b>📖 使用指南</b>\n\n"
    "/shop — 打开商店\n"
    "/orders — 我的订单\n"
    "/mykeys — 我的卡密\n"
    "/support — 提交工单\n"
    "/id — 查看我的数字 ID\n"
    "/help — 再看一遍这份说明\n\n"
    "<i>付款后如果超过 5 分钟没收到卡密，直接 /support 提工单。</i>"
)

HELP_GROUP = (
    "<b>🛠 群管理命令</b>\n\n"
    "<b>成员可用</b>\n"
    "/rules 群规 · /report 举报 · /id 查 ID\n\n"
    "<b>管理员</b>\n"
    "/ban /unban /kick — 封禁、解封、踢出\n"
    "/mute [时长] /unmute — 禁言，如 /mute 30m\n"
    "/warn [原因] /warns /unwarn /resetwarns — 警告\n"
    "/pin /unpin /del /purge — 消息管理\n"
    "/settings — 本群设置面板\n"
    "/setrules 文本 — 设置群规\n"
    "/addword 词 /delword 词 /words — 违禁词\n"
    "/captcha on|off · /welcome on|off\n"
    "/antilink on|off · /antiflood on|off\n"
    "/setwarnlimit 3 · /setlog -100xxxx\n"
)

HELP_ADMIN = (
    "<b>🛠 超级管理员面板</b>\n\n"
    "<b>经营</b>：/admin /stats /orders /confirm 单号 /deliver 单号\n"
    "<b>商品</b>：/products /addproduct /addkeys /delproduct\n"
    "<b>客服</b>：/tickets /reply 工单号 内容 /close 工单号\n"
    "<b>群发</b>：/broadcast · /push 目标 时间 内容 · /pushes\n"
    "<b>杂项</b>：/faqs /addfaq 关键词 | 回答 /set key value /user ID"
)

WELCOME_DEFAULT = (
    "👋 <b>{name}</b>，欢迎加入 <b>{chat}</b>！\n\n"
    "📖 先看 /rules 了解群规\n"
    "🆘 遇到问题 /report 呼叫管理\n"
    "🛒 购买或售后直接私聊我"
)

RULES_DEFAULT = (
    "<b>📜 群规</b>\n\n"
    "1. 禁止广告、拉人、外链\n"
    "2. 禁止刷屏与重复发言\n"
    "3. 禁止人身攻击和敏感内容\n"
    "4. 交易走私聊工单，群内不担保\n\n"
    "违者依次警告、禁言、移出；情节严重直接封禁。"
)

CAPTCHA = (
    "🛡 <b>{name}</b>，请在 {seconds} 秒内点击正确答案：\n\n<b>{a} + {b} = ?</b>"
)

CAPTCHA_OK = "✅ <b>{name}</b> 验证通过，欢迎加入 <b>{chat}</b>！"
CAPTCHA_FAIL = "❌ 答案不对，再点一次。"
CAPTCHA_TIMEOUT = "⏰ <b>{name}</b> 验证超时，已移出本群。"

SHOP_EMPTY = "🛒 商店还没上架商品，稍后再来看看。"
SHOP_HEADER = "🛒 <b>自助商店</b>\n\n选中商品查看详情，付款后自动发卡。\n第 {page}/{pages} 页"
PRODUCT_CARD = (
    "<b>{title}</b>\n"
    "<code>{code}</code>\n\n"
    "{description}\n\n"
    "💵 单价：<b>{price}</b>\n"
    "📦 库存：<b>{stock}</b> 件"
)
PRODUCT_SOLD_OUT = "\n\n🚫 <b>已售罄</b>，可以联系客服预约补货。"
QTY_PROMPT = "要买几件？库存 {stock} 件。"

PAYMENT_PAGE = (
    "🧾 <b>订单已创建</b>\n\n"
    "订单号：<code>{order_no}</code>\n"
    "商品：{title} × {qty}\n"
    "应付：<b>{total}</b>\n\n"
    "<b>付款方式</b>\n{instructions}\n\n"
    "付完点下面的「我已付款」，客服核对后自动发卡。"
)
DEFAULT_PAYMENT_INFO = (
    "人工收款：请联系客服获取收款码。\n"
    "付款备注里写上订单号，核对更快。"
)
PAY_CLICKED = "✅ 已通知客服核对订单 <code>{order_no}</code>，请稍候。\n\n客服确认后卡密会直接发到这里。"
ORDER_CANCELLED = "🚫 订单 <code>{order_no}</code> 已取消。"

KEYS_DELIVERED = (
    "🎉 <b>订单已发货</b>\n\n"
    "订单号：<code>{order_no}</code>\n"
    "商品：{title} × {qty}\n\n"
    "<b>卡密</b>\n{keys}\n\n"
    "<i>请及时保存，本条消息丢失可用 /mykeys 找回。</i>"
)

ORDERS_EMPTY = "📦 还没有订单。发 /shop 逛逛。"
ORDERS_HEADER = "📦 <b>我的订单</b>（最近 10 笔）"
MYKEYS_EMPTY = "🔑 还没有可用的卡密。"
MYKEYS_HEADER = "🔑 <b>我的卡密</b>"

TICKET_PROMPT = "🎫 请用一条消息描述你的问题，客服会尽快回复。\n\n<i>发 /cancel 放弃。</i>"
TICKET_CREATED = "🎫 工单 <b>#{ticket_id}</b> 已创建。\n客服回复会直接发到这里，请留意消息。"
TICKET_OPEN = (
    "🎫 你有一个进行中的工单 <b>#{ticket_id}</b>。\n"
    "直接发消息就在这里追加，客服会看到。\n"
    "问题解决后发 /closeticket 关闭。"
)
TICKET_CLOSED = "✅ 工单 <b>#{ticket_id}</b> 已关闭。"
TICKET_NONE = "你当前没有进行中的工单。发 /support 新建。"
TICKET_STAFF_HEADER = "📩 <b>工单 #{ticket_id}</b> · {user}\n"
TICKET_USER_REPLY = "📩 <b>工单 #{ticket_id}</b> · 用户追加：\n\n{text}"
TICKET_STAFF_REPLY = "💬 <b>客服回复</b>（工单 #{ticket_id}）：\n\n{text}"

FAQ_ANSWER = "💡 <b>自动回复</b>\n\n{answer}"

GROUP_ADDED = (
    "✅ 已加入 <b>{chat}</b>。\n\n"
    "请把我设为管理员并勾选「删除消息、封禁用户」，群管理功能才能生效。\n"
    "管理员发 /settings 打开设置面板。"
)
GROUP_REMOVED = "👋 已退出 {chat}，配置保留在这里。"

NOT_ADMIN = "⛔ 只有群管理员能执行这个操作。"
BOT_NO_RIGHTS = "⚠️ 我缺少「删除消息 / 封禁用户」权限，请先在群设置里授权。"
ADMIN_EXEMPT = "⛔ 对方是管理员，不能操作。"
TARGET_REQUIRED = "请回复一条目标用户的消息，或带上用户 ID。"
USER_NOT_FOUND = "找不到这个用户。"
ACTION_OK = "✅ 已处理：{detail}"
ACTION_FAIL = "⚠️ 操作失败：{detail}"

WARN_ADDED = "⚠️ {user} 收到警告（{count}/{limit}）\n原因：{reason}"
WARN_PUNISH = "🚷 {user} 警告已满 {limit} 次，执行处罚：{action}。"
WARNS_LIST = "⚠️ <b>{user}</b> 当前警告 {count} 次：\n{items}"
NO_WARNS = "✅ {user} 没有有效警告。"

FLOOD = "🌊 {user} 刷屏，已删除消息并处理。"
LINK_BLOCKED = "🔗 {user} 发送了违规链接，消息已删除。"
WORD_BLOCKED = "🚫 {user} 触发违禁词「{word}」，消息已删除。"

SETTINGS_PANEL = (
    "<b>⚙️ 本群设置</b> · {chat}\n\n"
    "👋 入群欢迎：{welcome}\n"
    "🛡 入群验证：{captcha}\n"
    "🔗 反链接：{antilink}\n"
    "🌊 防刷屏：{antiflood}（{limit} 条 / {window} 秒）\n"
    "⚠️ 警告上限：{warn_limit} 次 → {warn_action}\n"
    "🔇 默认禁言：{mute_minutes} 分钟\n"
    "📝 违禁词：{words} 个\n"
    "📡 日志频道：{log}"
)
SETTINGS_SAVED = "✅ 设置已更新。"

LOG_ACTION = (
    "🛡 <b>{action}</b>\n"
    "群：{chat}\n"
    "对象：{target}\n"
    "操作人：{admin}\n"
    "原因：{reason}"
)

ADMIN_PANEL = (
    "<b>🛠 管理后台</b>\n\n"
    "👥 用户：<b>{users}</b>（累计 {users_total}）\n"
    "💬 群组：<b>{chats}</b>\n"
    "🛒 商品：<b>{products}</b> · 库存 <b>{stock}</b>\n"
    "🧾 订单：<b>{orders}</b> · 待处理 <b>{pending_orders}</b>\n"
    "🎫 工单：<b>{open_tickets}</b> 个待回复\n"
    "💰 营收：<b>{revenue}</b> · 今日 <b>{revenue_today}</b>"
)
ADMIN_HELP_HINT = "\n\n发 /admin 打开面板，/help 查看全部命令。"

ORDER_STATUS = {
    "pending": "⏳ 待付款",
    "paid": "💳 待发货",
    "delivered": "✅ 已发货",
    "cancelled": "🚫 已取消",
    "refunded": "↩️ 已退款",
}
TICKET_STATUS = {"open": "🟢 处理中", "closed": "⚪ 已关闭"}


def order_status(code: str) -> str:
    return ORDER_STATUS.get(code, code)


def order_line(order: dict, title: str) -> str:
    return (
        f"<code>{order['order_no']}</code> · {esc(truncate(title, 18))} × {order['quantity']} · "
        f"{money(order['total_cents'], order['currency'])} · {order_status(order['status'])}"
    )


def keys_block(keys: list[str]) -> str:
    return "\n".join(f"<code>{esc(k)}</code>" for k in keys)


def product_card(product: dict, stock: int) -> str:
    text = PRODUCT_CARD.format(
        title=esc(product["title"]),
        code=esc(product["code"]),
        description=esc(product.get("description") or "暂无介绍"),
        price=money(product["price_cents"], product["currency"]),
        stock=stock,
    )
    return text + (PRODUCT_SOLD_OUT if stock <= 0 else "")


def payment_page(order: dict, title: str, instructions: str) -> str:
    return PAYMENT_PAGE.format(
        order_no=esc(order["order_no"]),
        title=esc(title),
        qty=order["quantity"],
        total=money(order["total_cents"], order["currency"]),
        instructions=instructions.strip(),
    )


def settings_panel(cfg: dict, chat_title: str, words: int) -> str:
    on_off = lambda v: "✅ 开" if v else "❌ 关"  # noqa: E731
    return SETTINGS_PANEL.format(
        chat=esc(chat_title),
        welcome=on_off(cfg["welcome_enabled"]),
        captcha=on_off(cfg["captcha_enabled"]),
        antilink=on_off(cfg["antilink_enabled"]),
        antiflood=on_off(cfg["antiflood_enabled"]),
        limit=cfg["antiflood_limit"],
        window=cfg["antiflood_window"],
        warn_limit=cfg["warn_limit"],
        warn_action=cfg["warn_action"],
        mute_minutes=cfg["mute_minutes"],
        words=words,
        log=cfg["log_chat_id"] or "未设置",
    )
