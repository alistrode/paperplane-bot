"""按固定间隔把一条广告从机器人发出（默认 dry-run，不发送）。

用法：
  python tools/relay_ad_3s.py                 # 预检：只查成员身份/权限，不发送
  python tools/relay_ad_3s.py --send -n 5     # 真发：每 3 秒 1 条，共 5 条
  python tools/relay_ad_3s.py --send --targets -1003888422704,@somegroup

设计要点：
  * 默认 dry-run，必须显式 --send 才会调用 sendMessage。
  * 发送前逐目标 getChatMember 检查，不是成员直接判 BLOCKED，绝不盲发。
  * 429 按 retry_after 退避，403/400 立即停止该目标，不重试。
  * 全部动作写 data/ad_send.log，带行时间戳。
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
from datetime import datetime
from pathlib import Path

import aiohttp

ROOT = Path(__file__).resolve().parents[1]
AD_FILE = ROOT / "data" / "ad_relay.txt"
LOG_FILE = ROOT / "data" / "ad_send.log"
PROXY = os.environ.get("PP_PROXY", "http://127.0.0.1:7897")
DEFAULT_TARGETS = ["-1003888422704"]  # Claude Code中文社区
API = "https://api.telegram.org/bot{token}/{method}"


def read_token() -> str:
    for line in (ROOT / ".env").read_text(encoding="utf-8-sig").splitlines():
        if line.startswith("BOT_TOKEN="):
            return line.split("=", 1)[1].strip()
    raise SystemExit("BOT_TOKEN not found in .env")


def log(msg: str) -> None:
    line = f"{datetime.now():%Y-%m-%d %H:%M:%S} | {msg}"
    print(line, flush=True)
    with LOG_FILE.open("a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def fingerprint(text: str) -> dict:
    return {
        "chars": len(text),
        "lines": text.count("\n") + 1,
        "links": text.count("http://") + text.count("https://"),
        "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
    }


async def call(session: aiohttp.ClientSession, token: str, method: str, **params):
    url = API.format(token=token, method=method)
    async with session.post(url, json=params, proxy=PROXY) as resp:
        return resp.status, await resp.json(content_type=None)


async def check_target(session, token, chat_id: str) -> str:
    status, data = await call(session, token, "getChat", chat_id=chat_id)
    if not data.get("ok"):
        return f"BLOCKED getChat {status} {data.get('description')}"
    chat = data["result"]
    status2, data2 = await call(
        session, token, "getChatMember", chat_id=chat["id"], user_id=BOT_ID(token)
    )
    if not data2.get("ok"):
        return f"BLOCKED member-check {status2} {data2.get('description')}"
    st = data2["result"].get("status")
    if st in ("left", "kicked"):
        return f"BLOCKED bot status={st} (not a member of {chat.get('title')})"
    return f"OK {chat.get('title')} ({chat.get('id')}) bot={st}"


def BOT_ID(token: str) -> int:  # noqa: N802 - token 自带 id，无需联网
    return int(token.split(":", 1)[0])


async def membership(session, token: str, chat_id: str) -> str:
    """返回机器人在该群的成员状态（member/administrator/left/...），失败时返回 'unknown'。"""
    status, data = await call(session, token, "getChatMember",
                              chat_id=chat_id, user_id=BOT_ID(token))
    if not data.get("ok"):
        return f"unknown({status})"
    return data["result"].get("status", "unknown")


async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--send", action="store_true", help="真正发送（默认只预检）")
    ap.add_argument("-n", "--count", type=int, default=1)
    ap.add_argument("--interval", type=float, default=3.0)
    ap.add_argument("--watch", action="store_true", help="等机器人被拉进群后再发")
    ap.add_argument("--watch-timeout", type=float, default=3600.0)
    ap.add_argument("--targets", default=",".join(DEFAULT_TARGETS))
    ap.add_argument("--text", default=str(AD_FILE))
    args = ap.parse_args()

    text = Path(args.text).read_text(encoding="utf-8").rstrip("\n")
    fp = fingerprint(text)
    token = read_token()
    targets = [t.strip() for t in args.targets.split(",") if t.strip()]

    log(f"MODE={'SEND' if args.send else 'DRY-RUN'} count={args.count} interval={args.interval}s")
    log(f"AD chars={fp['chars']} lines={fp['lines']} links={fp['links']} sha256={fp['sha256'][:16]}")
    log(f"BOT id={BOT_ID(token)} proxy={PROXY} targets={targets}")

    ok_targets = []
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=30)) as session:
        if args.watch:
            deadline = asyncio.get_event_loop().time() + args.watch_timeout
            while True:
                st = await membership(session, token, targets[0])
                if st in ("member", "administrator"):
                    log(f"watch: bot joined as {st} -> proceeding")
                    break
                if asyncio.get_event_loop().time() > deadline:
                    log(f"watch: timeout, bot still {st} -> abort")
                    return 6
                log(f"watch: bot status={st}, waiting 15s ...")
                await asyncio.sleep(15)

        for t in targets:
            try:
                verdict = await check_target(session, token, t)
            except Exception as exc:  # noqa: BLE001
                verdict = f"BLOCKED exception {type(exc).__name__}: {exc}"
            log(f"target {t}: {verdict}")
            if verdict.startswith("OK"):
                ok_targets.append(t)

        if not ok_targets:
            log("NO SENDABLE TARGET -> abort")
            return 2
        if not args.send:
            log("dry-run: would send %d message(s) every %.1fs. Nothing sent." % (args.count, args.interval))
            return 0

        sent = 0
        for i in range(args.count):
            for t in ok_targets:
                try:
                    status, data = await call(
                        session, token, "sendMessage",
                        chat_id=t, text=text, disable_web_page_preview=False,
                    )
                except Exception as exc:  # noqa: BLE001
                    log(f"send #{i + 1} {t}: EXCEPTION {type(exc).__name__}: {exc} -> stop")
                    return 3
                if data.get("ok"):
                    mid = data["result"].get("message_id")
                    log(f"send #{i + 1} {t}: OK message_id={mid}")
                    sent += 1
                else:
                    code = data.get("error_code")
                    desc = data.get("description")
                    log(f"send #{i + 1} {t}: FAIL {code} {desc}")
                    if code == 429:
                        retry = data.get("parameters", {}).get("retry_after", 5)
                        log(f"429 flood -> abort (retry_after={retry}s), no auto-retry")
                        return 4
                    return 5
            if i + 1 < args.count:
                await asyncio.sleep(args.interval)
        log(f"done. sent={sent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
