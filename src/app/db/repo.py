"""数据访问层：所有 SQL 集中在这里，handler 不直接写 SQL。"""

from __future__ import annotations

import secrets
from datetime import timedelta
from typing import Any, AsyncIterator

from app.db.database import Database
from app.utils.time import from_iso, now, now_iso, to_iso

CHAT_FIELDS = {
    "title", "is_active", "welcome_enabled", "welcome_text", "rules_text",
    "captcha_enabled", "captcha_timeout", "antilink_enabled", "antiflood_enabled",
    "antiflood_limit", "antiflood_window", "antiflood_action", "warn_limit",
    "warn_action", "mute_minutes", "log_chat_id",
}
PRODUCT_FIELDS = {"title", "description", "price_cents", "currency", "delivery_note", "is_active", "sort_order"}


class Repo:
    def __init__(self) -> None:
        self.db: Database | None = None

    async def connect(self, path: str) -> None:
        self.db = Database(path)
        await self.db.connect()

    async def close(self) -> None:
        if self.db:
            await self.db.close()
            self.db = None

    @property
    def _d(self) -> Database:
        if self.db is None:
            raise RuntimeError("Repo 未连接数据库")
        return self.db

    # ---------------------------------------------------------------- users
    async def upsert_user(
        self,
        tg_id: int,
        username: str | None = None,
        first_name: str | None = None,
        last_name: str | None = None,
        is_bot: bool = False,
        source: str | None = None,
    ) -> dict[str, Any]:
        ts = now_iso()
        await self._d.execute(
            """
            INSERT INTO users (tg_id, username, first_name, last_name, is_bot, source, created_at, last_seen_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(tg_id) DO UPDATE SET
                username=excluded.username,
                first_name=excluded.first_name,
                last_name=excluded.last_name,
                last_seen_at=excluded.last_seen_at
            """,
            (tg_id, username, first_name, last_name, int(is_bot), source, ts, ts),
        )
        return await self.get_user(tg_id) or {}

    async def get_user(self, tg_id: int) -> dict[str, Any] | None:
        return await self._d.fetchone("SELECT * FROM users WHERE tg_id=?", (tg_id,))

    async def set_user_blocked(self, tg_id: int, blocked: bool) -> None:
        await self._d.execute("UPDATE users SET is_blocked=? WHERE tg_id=?", (int(blocked), tg_id))

    async def count_users(self, active_only: bool = True) -> int:
        sql = "SELECT COUNT(*) AS c FROM users WHERE is_bot=0"
        if active_only:
            sql += " AND is_blocked=0"
        return int(await self._d.scalar(sql))

    async def iter_users(self, batch: int = 200) -> AsyncIterator[dict[str, Any]]:
        last = 0
        while True:
            rows = await self._d.fetchall(
                "SELECT * FROM users WHERE is_bot=0 AND is_blocked=0 AND id > ? ORDER BY id LIMIT ?",
                (last, batch),
            )
            if not rows:
                return
            for row in rows:
                yield row
            last = rows[-1]["id"]

    async def list_recent_users(self, limit: int = 10) -> list[dict[str, Any]]:
        return await self._d.fetchall(
            "SELECT * FROM users WHERE is_bot=0 ORDER BY id DESC LIMIT ?", (limit,)
        )

    # ---------------------------------------------------------------- chats
    async def upsert_chat(
        self, tg_id: int, title: str | None, chat_type: str, active: bool = True
    ) -> dict[str, Any]:
        ts = now_iso()
        await self._d.execute(
            """
            INSERT INTO chats (tg_id, title, chat_type, is_active, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(tg_id) DO UPDATE SET
                title=excluded.title, chat_type=excluded.chat_type,
                is_active=excluded.is_active, updated_at=excluded.updated_at
            """,
            (tg_id, title, chat_type, int(active), ts, ts),
        )
        return await self.get_chat(tg_id) or {}

    async def get_chat(self, tg_id: int) -> dict[str, Any] | None:
        return await self._d.fetchone("SELECT * FROM chats WHERE tg_id=?", (tg_id,))

    async def update_chat(self, tg_id: int, **fields: Any) -> None:
        clean = {k: v for k, v in fields.items() if k in CHAT_FIELDS}
        if not clean:
            return
        sets = ", ".join(f"{k}=?" for k in clean)
        await self._d.execute(
            f"UPDATE chats SET {sets}, updated_at=? WHERE tg_id=?",
            (*clean.values(), now_iso(), tg_id),
        )

    async def set_chat_active(self, tg_id: int, active: bool) -> None:
        await self._d.execute(
            "UPDATE chats SET is_active=?, updated_at=? WHERE tg_id=?",
            (int(active), now_iso(), tg_id),
        )

    async def list_active_chats(self) -> list[dict[str, Any]]:
        return await self._d.fetchall("SELECT * FROM chats WHERE is_active=1 ORDER BY id")

    async def count_chats(self) -> int:
        return int(await self._d.scalar("SELECT COUNT(*) FROM chats WHERE is_active=1"))

    # ---------------------------------------------------------------- warns
    async def add_warn(self, chat_id: int, user_id: int, admin_id: int | None, reason: str | None) -> int:
        await self._d.execute(
            "INSERT INTO warns (chat_id, user_id, admin_id, reason, created_at) VALUES (?, ?, ?, ?, ?)",
            (chat_id, user_id, admin_id, reason, now_iso()),
        )
        return await self.count_warns(chat_id, user_id)

    async def count_warns(self, chat_id: int, user_id: int) -> int:
        return int(await self._d.scalar(
            "SELECT COUNT(*) FROM warns WHERE chat_id=? AND user_id=? AND is_active=1",
            (chat_id, user_id),
        ))

    async def list_warns(self, chat_id: int, user_id: int) -> list[dict[str, Any]]:
        return await self._d.fetchall(
            "SELECT * FROM warns WHERE chat_id=? AND user_id=? AND is_active=1 ORDER BY id",
            (chat_id, user_id),
        )

    async def remove_last_warn(self, chat_id: int, user_id: int) -> bool:
        row = await self._d.fetchone(
            "SELECT id FROM warns WHERE chat_id=? AND user_id=? AND is_active=1 ORDER BY id DESC LIMIT 1",
            (chat_id, user_id),
        )
        if not row:
            return False
        await self._d.execute("UPDATE warns SET is_active=0 WHERE id=?", (row["id"],))
        return True

    async def clear_warns(self, chat_id: int, user_id: int) -> int:
        cur = await self._d.execute(
            "UPDATE warns SET is_active=0 WHERE chat_id=? AND user_id=? AND is_active=1",
            (chat_id, user_id),
        )
        return cur.rowcount or 0

    # ---------------------------------------------------------------- blacklist
    async def add_word(self, chat_id: int, word: str, action: str = "delete") -> bool:
        try:
            await self._d.execute(
                "INSERT INTO blacklist (chat_id, word, action, created_at) VALUES (?, ?, ?, ?)",
                (chat_id, word.strip().lower(), action, now_iso()),
            )
            return True
        except Exception:  # noqa: BLE001 - UNIQUE 冲突
            return False

    async def remove_word(self, chat_id: int, word: str) -> bool:
        cur = await self._d.execute(
            "DELETE FROM blacklist WHERE chat_id=? AND word=?", (chat_id, word.strip().lower())
        )
        return bool(cur.rowcount)

    async def list_words(self, chat_id: int) -> list[dict[str, Any]]:
        return await self._d.fetchall(
            "SELECT * FROM blacklist WHERE chat_id=? ORDER BY word", (chat_id,)
        )

    # ---------------------------------------------------------------- products
    async def create_product(
        self, code: str, title: str, description: str, price_cents: int,
        currency: str = "CNY", delivery_note: str | None = None,
    ) -> dict[str, Any]:
        ts = now_iso()
        await self._d.execute(
            """INSERT INTO products (code, title, description, price_cents, currency, delivery_note, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (code, title, description, price_cents, currency, delivery_note, ts, ts),
        )
        return await self.get_product_by_code(code) or {}

    async def update_product(self, product_id: int, **fields: Any) -> None:
        clean = {k: v for k, v in fields.items() if k in PRODUCT_FIELDS}
        if not clean:
            return
        sets = ", ".join(f"{k}=?" for k in clean)
        await self._d.execute(
            f"UPDATE products SET {sets}, updated_at=? WHERE id=?",
            (*clean.values(), now_iso(), product_id),
        )

    async def delete_product(self, product_id: int) -> None:
        await self._d.execute("DELETE FROM product_keys WHERE product_id=? AND is_sold=0", (product_id,))
        await self._d.execute("DELETE FROM products WHERE id=?", (product_id,))

    async def get_product(self, product_id: int) -> dict[str, Any] | None:
        return await self._d.fetchone("SELECT * FROM products WHERE id=?", (product_id,))

    async def get_product_by_code(self, code: str) -> dict[str, Any] | None:
        return await self._d.fetchone("SELECT * FROM products WHERE code=?", (code,))

    async def list_products(self, active_only: bool = True) -> list[dict[str, Any]]:
        sql = """SELECT p.*, (SELECT COUNT(*) FROM product_keys k WHERE k.product_id=p.id AND k.is_sold=0) AS stock
                 FROM products p"""
        if active_only:
            sql += " WHERE p.is_active=1"
        sql += " ORDER BY p.sort_order, p.id"
        return await self._d.fetchall(sql)

    async def count_products(self) -> int:
        return int(await self._d.scalar("SELECT COUNT(*) FROM products"))

    # ---------------------------------------------------------------- keys
    async def add_keys(self, product_id: int, secrets_list: list[str]) -> int:
        ts = now_iso()
        rows = [(product_id, s.strip(), ts) for s in secrets_list if s.strip()]
        if not rows:
            return 0
        before = int(await self._d.scalar("SELECT COUNT(*) FROM product_keys WHERE product_id=?", (product_id,)))
        await self._d.executemany(
            "INSERT OR IGNORE INTO product_keys (product_id, secret, created_at) VALUES (?, ?, ?)", rows
        )
        after = int(await self._d.scalar("SELECT COUNT(*) FROM product_keys WHERE product_id=?", (product_id,)))
        return after - before

    async def count_keys(self, product_id: int, available_only: bool = True) -> int:
        sql = "SELECT COUNT(*) FROM product_keys WHERE product_id=?"
        if available_only:
            sql += " AND is_sold=0"
        return int(await self._d.scalar(sql, (product_id,)))

    async def list_keys(self, product_id: int, available_only: bool = True, limit: int = 20) -> list[dict[str, Any]]:
        sql = "SELECT * FROM product_keys WHERE product_id=?"
        if available_only:
            sql += " AND is_sold=0"
        sql += " ORDER BY id DESC LIMIT ?"
        return await self._d.fetchall(sql, (product_id, limit))

    async def delete_unsold_keys(self, product_id: int) -> int:
        cur = await self._d.execute("DELETE FROM product_keys WHERE product_id=? AND is_sold=0", (product_id,))
        return cur.rowcount or 0

    # ---------------------------------------------------------------- orders
    async def create_order(self, user_id: int, product: dict[str, Any], quantity: int) -> dict[str, Any]:
        ts = now_iso()
        unit = int(product["price_cents"])
        total = unit * quantity
        for _ in range(3):
            order_no = self._order_no()
            try:
                await self._d.execute(
                    """INSERT INTO orders (order_no, user_id, product_id, quantity, unit_price_cents,
                       total_cents, currency, status, created_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, 'pending', ?)""",
                    (order_no, user_id, product["id"], quantity, unit, total, product["currency"], ts),
                )
                row = await self.get_order_by_no(order_no)
                if row:
                    return row
            except Exception:  # noqa: BLE001 - order_no 撞车重试
                continue
        raise RuntimeError("创建订单失败")

    @staticmethod
    def _order_no() -> str:
        return "PP" + now().strftime("%y%m%d%H%M%S") + secrets.token_hex(2).upper()

    async def get_order(self, order_id: int) -> dict[str, Any] | None:
        return await self._d.fetchone("SELECT * FROM orders WHERE id=?", (order_id,))

    async def get_order_by_no(self, order_no: str) -> dict[str, Any] | None:
        return await self._d.fetchone("SELECT * FROM orders WHERE order_no=?", (order_no.strip().upper(),))

    async def list_orders_by_user(self, user_id: int, limit: int = 10) -> list[dict[str, Any]]:
        return await self._d.fetchall(
            "SELECT * FROM orders WHERE user_id=? ORDER BY id DESC LIMIT ?", (user_id, limit)
        )

    async def list_orders_by_status(self, status: str, limit: int = 20) -> list[dict[str, Any]]:
        return await self._d.fetchall(
            "SELECT * FROM orders WHERE status=? ORDER BY id DESC LIMIT ?", (status, limit)
        )

    async def set_order_status(self, order_id: int, status: str, **fields: Any) -> None:
        allowed = {"payment_method", "payment_ref", "note", "paid_at", "delivered_at", "closed_at"}
        clean = {k: v for k, v in fields.items() if k in allowed}
        sets = ", ".join(f"{k}=?" for k in clean)
        sql = f"UPDATE orders SET status=?{', ' + sets if sets else ''} WHERE id=?"
        await self._d.execute(sql, (status, *clean.values(), order_id))

    async def mark_paid(self, order_id: int, method: str | None = None, ref: str | None = None) -> bool:
        cur = await self._d.execute(
            "UPDATE orders SET status='paid', paid_at=?, payment_method=?, payment_ref=? WHERE id=? AND status='pending'",
            (now_iso(), method, ref, order_id),
        )
        return bool(cur.rowcount)

    async def deliver_order(self, order_id: int) -> tuple[bool, list[str], str]:
        """把订单标记为已发货并原子分配卡密。返回 (成功, 卡密列表, 失败原因)。"""
        async with self._d.transaction() as tx:
            order = await tx.fetchone("SELECT * FROM orders WHERE id=?", (order_id,))
            if not order:
                return False, [], "订单不存在"
            if order["status"] not in ("paid", "delivering"):
                return False, [], f"订单状态为 {order['status']}，不可发货"
            keys = await tx.fetchall(
                "SELECT id, secret FROM product_keys WHERE product_id=? AND is_sold=0 ORDER BY id LIMIT ?",
                (order["product_id"], order["quantity"]),
            )
            if len(keys) < order["quantity"]:
                return False, [], f"库存不足：需要 {order['quantity']}，剩余 {len(keys)}"
            ids = [k["id"] for k in keys]
            marks = ",".join("?" * len(ids))
            await tx.execute(
                f"UPDATE product_keys SET is_sold=1, order_id=?, sold_at=? WHERE id IN ({marks})",
                (order_id, now_iso(), *ids),
            )
            await tx.execute(
                "UPDATE orders SET status='delivered', delivered_at=? WHERE id=?", (now_iso(), order_id)
            )
            return True, [k["secret"] for k in keys], ""

    async def get_order_keys(self, order_id: int) -> list[str]:
        rows = await self._d.fetchall(
            "SELECT secret FROM product_keys WHERE order_id=? ORDER BY id", (order_id,)
        )
        return [r["secret"] for r in rows]

    async def count_orders(self) -> int:
        return int(await self._d.scalar("SELECT COUNT(*) FROM orders"))

    async def count_pending_orders(self) -> int:
        return int(await self._d.scalar("SELECT COUNT(*) FROM orders WHERE status='pending'"))

    async def revenue_cents(self, paid_only: bool = True) -> int:
        sql = "SELECT COALESCE(SUM(total_cents),0) FROM orders"
        if paid_only:
            sql += " WHERE status IN ('paid','delivered')"
        return int(await self._d.scalar(sql))

    async def revenue_since(self, since_iso: str) -> int:
        return int(await self._d.scalar(
            "SELECT COALESCE(SUM(total_cents),0) FROM orders WHERE status IN ('paid','delivered') AND paid_at>=?",
            (since_iso,),
        ))

    async def cancel_stale_orders(self, hours: int = 48) -> int:
        cutoff = to_iso(now() - timedelta(hours=hours))
        cur = await self._d.execute(
            "UPDATE orders SET status='cancelled', closed_at=? WHERE status='pending' AND created_at<?",
            (now_iso(), cutoff),
        )
        return cur.rowcount or 0

    # ---------------------------------------------------------------- payments
    async def create_payment(
        self, order_id: int, provider: str, amount_cents: int,
        external_id: str | None = None, payload: str | None = None,
    ) -> int:
        ts = now_iso()
        cur = await self._d.execute(
            """INSERT INTO payments (order_id, provider, external_id, amount_cents, status, payload, created_at, updated_at)
               VALUES (?, ?, ?, ?, 'pending', ?, ?, ?)""",
            (order_id, provider, external_id, amount_cents, payload, ts, ts),
        )
        return int(cur.lastrowid or 0)

    async def get_payment_by_external(self, external_id: str) -> dict[str, Any] | None:
        return await self._d.fetchone("SELECT * FROM payments WHERE external_id=?", (external_id,))

    async def update_payment(self, payment_id: int, status: str, payload: str | None = None) -> None:
        await self._d.execute(
            "UPDATE payments SET status=?, payload=COALESCE(?, payload), updated_at=? WHERE id=?",
            (status, payload, now_iso(), payment_id),
        )

    # ---------------------------------------------------------------- tickets
    async def create_ticket(self, user_id: int, subject: str, text: str) -> dict[str, Any]:
        ts = now_iso()
        cur = await self._d.execute(
            "INSERT INTO tickets (user_id, subject, status, created_at, updated_at) VALUES (?, ?, 'open', ?, ?)",
            (user_id, subject, ts, ts),
        )
        ticket_id = int(cur.lastrowid or 0)
        await self.add_ticket_message(ticket_id, user_id, text, is_staff=False)
        return await self.get_ticket(ticket_id) or {}

    async def get_ticket(self, ticket_id: int) -> dict[str, Any] | None:
        return await self._d.fetchone("SELECT * FROM tickets WHERE id=?", (ticket_id,))

    async def get_open_ticket_for_user(self, user_id: int) -> dict[str, Any] | None:
        return await self._d.fetchone(
            "SELECT * FROM tickets WHERE user_id=? AND status='open' ORDER BY id DESC LIMIT 1", (user_id,)
        )

    async def list_tickets(self, status: str | None = "open", limit: int = 20) -> list[dict[str, Any]]:
        sql = """SELECT t.*, u.username, u.first_name
                 FROM tickets t LEFT JOIN users u ON u.tg_id=t.user_id"""
        params: list[Any] = []
        if status:
            sql += " WHERE t.status=?"
            params.append(status)
        sql += " ORDER BY t.updated_at DESC LIMIT ?"
        params.append(limit)
        return await self._d.fetchall(sql, params)

    async def add_ticket_message(
        self, ticket_id: int, sender_id: int, text: str, is_staff: bool = False
    ) -> int:
        ts = now_iso()
        cur = await self._d.execute(
            """INSERT INTO ticket_messages (ticket_id, sender_id, is_staff, text, created_at)
               VALUES (?, ?, ?, ?, ?)""",
            (ticket_id, sender_id, int(is_staff), text, ts),
        )
        await self._d.execute("UPDATE tickets SET updated_at=? WHERE id=?", (ts, ticket_id))
        return int(cur.lastrowid or 0)

    async def attach_relay(self, message_id: int, chat_id: int, relay_message_id: int) -> None:
        await self._d.execute(
            "UPDATE ticket_messages SET relay_chat_id=?, relay_message_id=? WHERE id=?",
            (chat_id, relay_message_id, message_id),
        )

    async def get_ticket_by_relay(self, chat_id: int, relay_message_id: int) -> dict[str, Any] | None:
        return await self._d.fetchone(
            """SELECT m.*, t.status AS ticket_status, t.user_id AS ticket_user_id
               FROM ticket_messages m JOIN tickets t ON t.id=m.ticket_id
               WHERE m.relay_chat_id=? AND m.relay_message_id=?""",
            (chat_id, relay_message_id),
        )

    async def close_ticket(self, ticket_id: int) -> bool:
        cur = await self._d.execute(
            "UPDATE tickets SET status='closed', closed_at=?, updated_at=? WHERE id=? AND status!='closed'",
            (now_iso(), now_iso(), ticket_id),
        )
        return bool(cur.rowcount)

    async def last_ticket_message(self, ticket_id: int) -> dict[str, Any] | None:
        return await self._d.fetchone(
            "SELECT * FROM ticket_messages WHERE ticket_id=? ORDER BY id DESC LIMIT 1", (ticket_id,)
        )

    async def list_ticket_messages(self, ticket_id: int, limit: int = 20) -> list[dict[str, Any]]:
        return await self._d.fetchall(
            "SELECT * FROM ticket_messages WHERE ticket_id=? ORDER BY id LIMIT ?", (ticket_id, limit)
        )

    async def count_open_tickets(self) -> int:
        return int(await self._d.scalar("SELECT COUNT(*) FROM tickets WHERE status='open'"))

    # ---------------------------------------------------------------- faq
    async def add_faq(self, keyword: str, answer: str) -> int:
        cur = await self._d.execute(
            "INSERT INTO faqs (keyword, answer, created_at) VALUES (?, ?, ?)",
            (keyword.strip(), answer.strip(), now_iso()),
        )
        return int(cur.lastrowid or 0)

    async def list_faqs(self) -> list[dict[str, Any]]:
        return await self._d.fetchall("SELECT * FROM faqs ORDER BY id")

    async def delete_faq(self, faq_id: int) -> bool:
        cur = await self._d.execute("DELETE FROM faqs WHERE id=?", (faq_id,))
        return bool(cur.rowcount)

    async def match_faq(self, text: str) -> dict[str, Any] | None:
        if not text:
            return None
        low = text.lower()
        rows = await self._d.fetchall("SELECT * FROM faqs WHERE is_active=1")
        hits = [r for r in rows if r["keyword"].lower() in low]
        return max(hits, key=lambda r: len(r["keyword"])) if hits else None

    # ---------------------------------------------------------------- broadcast
    async def create_broadcast(self, admin_id: int, target: str, text: str, total: int) -> int:
        cur = await self._d.execute(
            "INSERT INTO broadcasts (admin_id, target, text, total, created_at) VALUES (?, ?, ?, ?, ?)",
            (admin_id, target, text, total, now_iso()),
        )
        return int(cur.lastrowid or 0)

    async def update_broadcast(self, broadcast_id: int, sent: int, failed: int) -> None:
        await self._d.execute(
            "UPDATE broadcasts SET sent=?, failed=? WHERE id=?", (sent, failed, broadcast_id)
        )

    async def finish_broadcast(self, broadcast_id: int, sent: int, failed: int, status: str = "done") -> None:
        await self._d.execute(
            "UPDATE broadcasts SET sent=?, failed=?, status=?, finished_at=? WHERE id=?",
            (sent, failed, status, now_iso(), broadcast_id),
        )

    async def list_broadcasts(self, limit: int = 10) -> list[dict[str, Any]]:
        return await self._d.fetchall("SELECT * FROM broadcasts ORDER BY id DESC LIMIT ?", (limit,))

    # ---------------------------------------------------------------- scheduled
    async def create_scheduled(self, target: str, text: str, run_at: str) -> int:
        cur = await self._d.execute(
            "INSERT INTO scheduled_pushes (target, text, run_at, created_at) VALUES (?, ?, ?, ?)",
            (target, text, run_at, now_iso()),
        )
        return int(cur.lastrowid or 0)

    async def due_scheduled(self, now_iso_str: str | None = None) -> list[dict[str, Any]]:
        return await self._d.fetchall(
            "SELECT * FROM scheduled_pushes WHERE status='pending' AND run_at<=? ORDER BY run_at",
            (now_iso_str or now_iso(),),
        )

    async def mark_scheduled(self, push_id: int, status: str) -> None:
        await self._d.execute(
            "UPDATE scheduled_pushes SET status=?, sent_at=? WHERE id=?",
            (status, now_iso() if status == "sent" else None, push_id),
        )

    async def list_scheduled(self, limit: int = 10) -> list[dict[str, Any]]:
        return await self._d.fetchall(
            "SELECT * FROM scheduled_pushes ORDER BY run_at DESC LIMIT ?", (limit,)
        )

    async def cancel_scheduled(self, push_id: int) -> bool:
        cur = await self._d.execute(
            "UPDATE scheduled_pushes SET status='cancelled' WHERE id=? AND status='pending'", (push_id,)
        )
        return bool(cur.rowcount)

    # ---------------------------------------------------------------- captcha
    async def save_captcha(
        self, chat_id: int, user_id: int, message_id: int | None, answer: str, expires_at: str
    ) -> None:
        await self._d.execute(
            """INSERT INTO captchas (chat_id, user_id, message_id, answer, expires_at)
               VALUES (?, ?, ?, ?, ?)
               ON CONFLICT(chat_id, user_id) DO UPDATE SET
                 message_id=excluded.message_id, answer=excluded.answer, expires_at=excluded.expires_at""",
            (chat_id, user_id, message_id, answer, expires_at),
        )

    async def get_captcha(self, chat_id: int, user_id: int) -> dict[str, Any] | None:
        return await self._d.fetchone(
            "SELECT * FROM captchas WHERE chat_id=? AND user_id=?", (chat_id, user_id)
        )

    async def delete_captcha(self, chat_id: int, user_id: int) -> None:
        await self._d.execute(
            "DELETE FROM captchas WHERE chat_id=? AND user_id=?", (chat_id, user_id)
        )

    async def purge_expired_captchas(self, now_iso_str: str | None = None) -> list[dict[str, Any]]:
        stamp = now_iso_str or now_iso()
        rows = await self._d.fetchall("SELECT * FROM captchas WHERE expires_at<=?", (stamp,))
        if rows:
            await self._d.execute("DELETE FROM captchas WHERE expires_at<=?", (stamp,))
        return rows

    # ---------------------------------------------------------------- settings
    async def get_setting(self, key: str, default: str | None = None) -> str | None:
        row = await self._d.fetchone("SELECT value FROM settings WHERE key=?", (key,))
        return row["value"] if row else default

    async def set_setting(self, key: str, value: str) -> None:
        await self._d.execute(
            "INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, value),
        )

    # ---------------------------------------------------------------- stats
    async def stats(self) -> dict[str, Any]:
        today_start = now().replace(hour=0, minute=0, second=0, microsecond=0)
        return {
            "users": await self.count_users(),
            "users_total": int(await self._d.scalar("SELECT COUNT(*) FROM users WHERE is_bot=0")),
            "chats": await self.count_chats(),
            "products": await self.count_products(),
            "stock": int(await self._d.scalar("SELECT COUNT(*) FROM product_keys WHERE is_sold=0")),
            "orders": await self.count_orders(),
            "pending_orders": await self.count_pending_orders(),
            "open_tickets": await self.count_open_tickets(),
            "revenue": await self.revenue_cents(),
            "revenue_today": await self.revenue_since(to_iso(today_start)),
        }

    # ---------------------------------------------------------------- misc
    async def order_age_hours(self, order: dict[str, Any]) -> float:
        created = from_iso(order.get("created_at"))
        return (now() - created).total_seconds() / 3600 if created else 0.0


repo = Repo()
