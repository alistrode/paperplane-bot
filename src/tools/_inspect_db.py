"""只读巡检：输出表结构/行数/关键配置，不写库、不发消息。"""
import json
import sqlite3
import sys
from pathlib import Path

db = Path(__file__).resolve().parent.parent / "data" / "bot.db"
con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
con.row_factory = sqlite3.Row

tabs = [r[0] for r in con.execute(
    "select name from sqlite_master where type='table' order by name")]
print("DB:", db, "size=", db.stat().st_size)
print("TABLES:")
for t in tabs:
    try:
        n = con.execute(f'select count(*) from "{t}"').fetchone()[0]
        print(f"  {t:26s} {n}")
    except Exception as e:
        print(f"  {t:26s} ERR {e}")

out = {}
for t in ("settings", "users", "chats", "products", "orders", "tickets"):
    if t in tabs:
        try:
            rows = [dict(r) for r in con.execute(f'select * from "{t}" limit 12')]
            out[t] = rows
        except Exception as e:
            out[t] = f"ERR {e}"
print("\nSAMPLES:")
print(json.dumps(out, ensure_ascii=False, indent=1, default=str)[:6000])
