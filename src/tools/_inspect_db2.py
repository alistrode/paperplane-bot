"""只读巡检（直连 live DB，检查 WAL 是否可见行）。"""
import sqlite3
from pathlib import Path

db = Path(r"C:\Users\LiZheKang\Downloads\paperplane-bot\data\bot.db")
con = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=5)
print("journal_mode:", con.execute("pragma journal_mode").fetchone())
for t in ("users", "chats", "settings", "products", "orders", "scheduled_pushes"):
    try:
        n = con.execute(f'select count(*) from "{t}"').fetchone()[0]
        print(f"{t:18s} {n}")
    except Exception as exc:  # noqa: BLE001
        print(t, "ERR", exc)
print("users:", [tuple(r)[:6] for r in con.execute("select * from users limit 5")])
