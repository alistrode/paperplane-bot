-- 纸飞机机器人 · SQLite schema（幂等，可重复执行）
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    tg_id         INTEGER NOT NULL UNIQUE,
    username      TEXT,
    first_name    TEXT,
    last_name     TEXT,
    is_bot        INTEGER NOT NULL DEFAULT 0,
    is_blocked    INTEGER NOT NULL DEFAULT 0,
    source        TEXT,
    created_at    TEXT NOT NULL,
    last_seen_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS chats (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    tg_id              INTEGER NOT NULL UNIQUE,
    title              TEXT,
    chat_type          TEXT,
    is_active          INTEGER NOT NULL DEFAULT 1,
    welcome_enabled    INTEGER NOT NULL DEFAULT 1,
    welcome_text       TEXT,
    rules_text         TEXT,
    captcha_enabled    INTEGER NOT NULL DEFAULT 0,
    captcha_timeout    INTEGER NOT NULL DEFAULT 120,
    antilink_enabled   INTEGER NOT NULL DEFAULT 0,
    antiflood_enabled  INTEGER NOT NULL DEFAULT 0,
    antiflood_limit    INTEGER NOT NULL DEFAULT 10,
    antiflood_window   INTEGER NOT NULL DEFAULT 10,
    antiflood_action   TEXT NOT NULL DEFAULT 'mute',
    warn_limit         INTEGER NOT NULL DEFAULT 3,
    warn_action        TEXT NOT NULL DEFAULT 'mute',
    mute_minutes       INTEGER NOT NULL DEFAULT 60,
    log_chat_id        INTEGER,
    created_at         TEXT NOT NULL,
    updated_at         TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS warns (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    chat_id     INTEGER NOT NULL,
    user_id     INTEGER NOT NULL,
    admin_id    INTEGER,
    reason      TEXT,
    is_active   INTEGER NOT NULL DEFAULT 1,
    created_at  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_warns_chat_user ON warns(chat_id, user_id);

CREATE TABLE IF NOT EXISTS blacklist (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    chat_id     INTEGER NOT NULL,
    word        TEXT NOT NULL,
    action      TEXT NOT NULL DEFAULT 'delete',
    created_at  TEXT NOT NULL,
    UNIQUE(chat_id, word)
);

CREATE TABLE IF NOT EXISTS products (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    code           TEXT NOT NULL UNIQUE,
    title          TEXT NOT NULL,
    description    TEXT,
    price_cents    INTEGER NOT NULL DEFAULT 0,
    currency       TEXT NOT NULL DEFAULT 'CNY',
    delivery_note  TEXT,
    is_active      INTEGER NOT NULL DEFAULT 1,
    sort_order     INTEGER NOT NULL DEFAULT 0,
    created_at     TEXT NOT NULL,
    updated_at     TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS product_keys (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id  INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    secret      TEXT NOT NULL,
    is_sold     INTEGER NOT NULL DEFAULT 0,
    order_id    INTEGER,
    created_at  TEXT NOT NULL,
    sold_at     TEXT,
    UNIQUE(product_id, secret)
);
CREATE INDEX IF NOT EXISTS idx_keys_stock ON product_keys(product_id, is_sold);

CREATE TABLE IF NOT EXISTS orders (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    order_no          TEXT NOT NULL UNIQUE,
    user_id           INTEGER NOT NULL,
    product_id        INTEGER NOT NULL,
    quantity          INTEGER NOT NULL,
    unit_price_cents  INTEGER NOT NULL,
    total_cents       INTEGER NOT NULL,
    currency          TEXT NOT NULL DEFAULT 'CNY',
    status            TEXT NOT NULL DEFAULT 'pending',
    payment_method    TEXT,
    payment_ref       TEXT,
    note              TEXT,
    created_at        TEXT NOT NULL,
    paid_at           TEXT,
    delivered_at      TEXT,
    closed_at         TEXT
);
CREATE INDEX IF NOT EXISTS idx_orders_user ON orders(user_id);
CREATE INDEX IF NOT EXISTS idx_orders_status ON orders(status);

CREATE TABLE IF NOT EXISTS payments (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id      INTEGER NOT NULL,
    provider      TEXT NOT NULL,
    external_id   TEXT,
    amount_cents  INTEGER,
    status        TEXT NOT NULL DEFAULT 'pending',
    payload       TEXT,
    created_at    TEXT NOT NULL,
    updated_at    TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_payments_external ON payments(external_id);

CREATE TABLE IF NOT EXISTS tickets (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL,
    subject     TEXT,
    status      TEXT NOT NULL DEFAULT 'open',
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL,
    closed_at   TEXT
);
CREATE INDEX IF NOT EXISTS idx_tickets_user ON tickets(user_id, status);

CREATE TABLE IF NOT EXISTS ticket_messages (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    ticket_id         INTEGER NOT NULL REFERENCES tickets(id) ON DELETE CASCADE,
    sender_id         INTEGER NOT NULL,
    is_staff          INTEGER NOT NULL DEFAULT 0,
    text              TEXT NOT NULL,
    relay_chat_id     INTEGER,
    relay_message_id  INTEGER,
    created_at        TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_ticket_msgs ON ticket_messages(ticket_id);

CREATE TABLE IF NOT EXISTS faqs (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    keyword     TEXT NOT NULL,
    answer      TEXT NOT NULL,
    is_active   INTEGER NOT NULL DEFAULT 1,
    created_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS broadcasts (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    admin_id    INTEGER,
    target      TEXT NOT NULL,
    text        TEXT NOT NULL,
    status      TEXT NOT NULL DEFAULT 'running',
    total       INTEGER NOT NULL DEFAULT 0,
    sent        INTEGER NOT NULL DEFAULT 0,
    failed      INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT NOT NULL,
    finished_at TEXT
);

CREATE TABLE IF NOT EXISTS scheduled_pushes (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    target      TEXT NOT NULL,
    text        TEXT NOT NULL,
    run_at      TEXT NOT NULL,
    status      TEXT NOT NULL DEFAULT 'pending',
    created_at  TEXT NOT NULL,
    sent_at     TEXT
);

CREATE TABLE IF NOT EXISTS captchas (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    chat_id     INTEGER NOT NULL,
    user_id     INTEGER NOT NULL,
    message_id  INTEGER,
    answer      TEXT NOT NULL,
    expires_at  TEXT NOT NULL,
    UNIQUE(chat_id, user_id)
);

CREATE TABLE IF NOT EXISTS settings (
    key    TEXT PRIMARY KEY,
    value  TEXT
);
