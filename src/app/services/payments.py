"""支付抽象。

内置两种实现：
- ManualProvider：人工收款，管理员在后台点「确认收款」。
- HmacWebhookProvider：对接任意支付网关，网关回调 /payments/callback，
  用 HMAC-SHA256(secret, raw_body) 验签，JSON 至少包含 order_no 与 amount_cents。

要接支付宝/Stripe/易支付，实现 PaymentProvider 协议并替换 provider 即可。
"""

from __future__ import annotations

import hashlib
import hmac
import json
from dataclasses import dataclass
from typing import Any, Protocol

from app.config import settings
from app.services.shop import payment_instructions


@dataclass
class PaymentIntent:
    provider: str
    text: str
    url: str | None = None
    payload: dict[str, Any] | None = None


class PaymentProvider(Protocol):
    name: str

    async def create_checkout(self, order: dict) -> PaymentIntent: ...

    def verify_callback(self, body: bytes, signature: str | None) -> dict[str, Any] | None: ...


class ManualProvider:
    name = "manual"

    async def create_checkout(self, order: dict) -> PaymentIntent:
        return PaymentIntent(provider=self.name, text=await payment_instructions())

    def verify_callback(self, body: bytes, signature: str | None) -> dict[str, Any] | None:
        return None


class HmacWebhookProvider:
    name = "hmac"

    def __init__(self, secret: str | None = None) -> None:
        self.secret = secret if secret is not None else settings.payment_webhook_secret

    def sign(self, body: bytes) -> str:
        return hmac.new(self.secret.encode("utf-8"), body, hashlib.sha256).hexdigest()

    def verify_callback(self, body: bytes, signature: str | None) -> dict[str, Any] | None:
        if not self.secret or not signature:
            return None
        if not hmac.compare_digest(self.sign(body), signature.strip().lower()):
            return None
        try:
            data = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return None
        if not isinstance(data, dict) or "order_no" not in data:
            return None
        return data


provider: PaymentProvider = ManualProvider()
manual_provider = ManualProvider()
webhook_provider = HmacWebhookProvider()
