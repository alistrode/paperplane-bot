"""本地启动入口：python run.py

带单实例锁：重复双击快捷方式不会起两个轮询进程（Telegram 会报 409 Conflict）。
"""

import asyncio
import sys
from pathlib import Path


def single_instance_lock():
    """Windows 下用文件锁保证只跑一个实例；其他平台直接放行。"""
    if sys.platform != "win32":
        return None
    import msvcrt

    data_dir = Path(__file__).resolve().parent / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    handle = open(data_dir / "bot.lock", "a+", encoding="utf-8")
    # 锁第 0 个字节；文件可以为空，Windows 允许锁定 EOF 之外的范围
    handle.seek(0)
    try:
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        handle.close()
        return None
    return handle


if __name__ == "__main__":
    lock = single_instance_lock()
    if lock is None:
        print("纸飞机机器人已经在运行了，不用重复启动。")
        sys.exit(0)
    try:
        from app.bot import main

        asyncio.run(main())
    except KeyboardInterrupt:
        sys.exit(0)
