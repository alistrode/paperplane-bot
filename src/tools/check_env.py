"""启动前检查 .env 是否填好（供 start.bat 调用，兼容 Windows 记事本可能写入的 BOM）。"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import settings  # noqa: E402


def main() -> int:
    missing = []
    if not settings.bot_token:
        missing.append("BOT_TOKEN")
    if not settings.admins:
        missing.append("ADMIN_IDS")
    if not missing:
        return 0

    print()
    print("[ERROR] .env 还没填好，缺少：" + "、".join(missing))
    if "BOT_TOKEN" in missing:
        print("  BOT_TOKEN：找 @BotFather 发 /newbot 或 /token 获取")
    if "ADMIN_IDS" in missing:
        print("  ADMIN_IDS：找 @userinfobot 查自己的数字 ID")
    print("用记事本打开项目目录下的 .env，填好后重新双击快捷方式。")
    return 1


if __name__ == "__main__":
    sys.exit(main())
