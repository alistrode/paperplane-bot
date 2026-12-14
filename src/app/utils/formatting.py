"""文本渲染工具。所有用户内容进 HTML 前必须 esc()。"""

from __future__ import annotations

import html
import re

_SYMBOL = {"CNY": "¥", "RMB": "¥", "USD": "$", "EUR": "€", "USDT": "₮", "TRX": "TRX "}

_PLACEHOLDER = re.compile(r"\{(\w+)\}")


def esc(value: object) -> str:
    return html.escape(str(value if value is not None else ""), quote=False)


def mention(user_id: int | None, name: str | None) -> str:
    label = esc(name or "用户")
    if not user_id:
        return label
    return f'<a href="tg://user?id={int(user_id)}">{label}</a>'


def truncate(text: str, limit: int = 120) -> str:
    text = (text or "").strip().replace("\n", " ")
    return text if len(text) <= limit else text[: limit - 1] + "…"


def money(cents: int | None, currency: str = "CNY") -> str:
    cents = int(cents or 0)
    symbol = _SYMBOL.get((currency or "CNY").upper(), f"{currency} ")
    return f"{symbol}{cents / 100:.2f}"


def render(template: str, **values: object) -> str:
    """安全替换 {name} 占位符：值做 HTML 转义，未知占位符原样保留。"""
    safe = {k: esc(v) for k, v in values.items()
            if k not in {"template", "self", "cls"}}
    return _PLACEHOLDER.sub(
        lambda m: safe[m.group(1)] if m.group(1) in safe else m.group(0), template
    )


def chunks(text: str, size: int = 3500) -> list[str]:
    text = text or ""
    if len(text) <= size:
        return [text]
    out, buf = [], ""
    for line in text.splitlines(keepends=True):
        while len(line) > size:
            out.append(line[:size])
            line = line[size:]
        if len(buf) + len(line) > size:
            out.append(buf)
            buf = line
        else:
            buf += line
    if buf:
        out.append(buf)
    return out
