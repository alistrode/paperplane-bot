"""内置支付回调服务（aiohttp）。

POST /payments/callback
Header: X-Signature: hex(hmac_sha256(secret, raw_body))
Body: {"order_no": "...", "amount_cents": 990, "provider": "alipay", "external_id": "..."}
"""

from __future__ import annotations

import logging

from aiogram import Bot
from aiohttp import web

from app.config import settings
from app.db import repo
from app.keyboards import confirm_order
from app.services import shop
from app.services.payments import webhook_provider
from app.utils.formatting import esc

logger = logging.getLogger(__name__)
BOT_KEY: web.AppKey[Bot] = web.AppKey("bot", Bot)


async def _health(request: web.Request) -> web.Response:
    return web.json_response({"ok": True})


async def _callback(request: web.Request) -> web.Response:
    body = await request.read()
    data = webhook_provider.verify_callback(body, request.headers.get("X-Signature"))
    if data is None:
        logger.warning("支付回调验签失败，来源 %s", request.remote)
        return web.json_response({"ok": False, "error": "invalid signature"}, status=401)

    order_no = str(data.get("order_no") or "").strip()
    order = await repo.get_order_by_no(order_no)
    if not order:
        return web.json_response({"ok": False, "error": "order not found"}, status=404)

    amount = int(data.get("amount_cents") or order["total_cents"])
    if amount != int(order["total_cents"]):
        logger.warning("回调金额不符：订单 %s 应付 %s 实收 %s", order_no, order["total_cents"], amount)
        return web.json_response({"ok": False, "error": "amount mismatch"}, status=400)

    if order["status"] not in {"pending", "paid"}:
        return web.json_response({"ok": True, "duplicate": True, "status": order["status"]})

    if order["status"] == "pending":
        paid = await repo.mark_paid(
            order["id"], str(data.get("provider") or "webhook"), str(data.get("external_id") or "")
        )
        if not paid:
            return web.json_response({"ok": True, "duplicate": True})
        await repo.create_payment(
            order["id"], str(data.get("provider") or "webhook"), amount, str(data.get("external_id") or "")
        )

    bot: Bot = request.app[BOT_KEY]
    order = await repo.get_order(order["id"]) or order
    product = await repo.get_product(order["product_id"])
    ok, keys, reason = await shop.deliver(bot, order, product)
    if not ok:
        logger.error("自动发货失败：%s", reason)
        await shop.notify_admins(
            bot,
            f"⚠️ <b>自动发货失败</b>\n订单：<code>{esc(order['order_no'])}</code>\n原因：{esc(reason)}",
            confirm_order(order["id"]),
        )
        return web.json_response({"ok": True, "delivered": False, "reason": reason})

    logger.info("订单 %s 支付回调成功，已发 %s 条卡密", order["order_no"], len(keys))
    return web.json_response({"ok": True, "delivered": True})


async def start_webhook_server(bot: Bot) -> web.AppRunner | None:
    if settings.payment_webhook_port <= 0:
        return None
    app = web.Application()
    app[BOT_KEY] = bot
    app.router.add_get("/healthz", _health)
    app.router.add_post("/payments/callback", _callback)

    runner = web.AppRunner(app, access_log=None)
    await runner.setup()
    site = web.TCPSite(runner, settings.payment_webhook_host, settings.payment_webhook_port)
    try:
        await site.start()
    except OSError as exc:
        logger.warning("支付回调端口启动失败（%s），本次跳过：%s", settings.payment_webhook_port, exc)
        await runner.cleanup()
        return None
    logger.info(
        "支付回调服务：http://%s:%s/payments/callback（验签密钥%s）",
        settings.payment_webhook_host,
        settings.payment_webhook_port,
        "已配置" if settings.payment_webhook_secret else "未配置，接口将拒绝所有请求",
    )
    return runner
