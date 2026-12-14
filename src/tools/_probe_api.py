"""只读探活：通过本地代理调用 Bot API 的 getMe / getWebhookInfo，不发任何消息。"""
import asyncio
import json
import sys

import aiohttp


async def main() -> int:
    token = sys.argv[1]
    proxy = sys.argv[2] if len(sys.argv) > 2 else "http://127.0.0.1:17898"
    base = f"https://api.telegram.org/bot{token}"
    out = {"proxy": proxy}
    timeout = aiohttp.ClientTimeout(total=30, connect=15)
    async with aiohttp.ClientSession(timeout=timeout) as s:
        for method in ("getMe", "getWebhookInfo"):
            try:
                async with s.get(f"{base}/{method}", proxy=proxy) as r:
                    body = await r.text()
                    out[method] = {"status": r.status, "body": body[:800]}
            except Exception as e:  # noqa: BLE001
                out[method] = {"error": f"{type(e).__name__}: {e}"}
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
