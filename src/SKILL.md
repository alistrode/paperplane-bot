# paperplane-bot

## 何时使用

在本仓库（`src/`）上做纸飞机 Telegram 机器人的配置、启动、测试、排障或打包时加载。

## 命令索引（命令 → 等价源码/脚本）

| 目的 | 命令 | 等价源码 |
| --- | --- | --- |
| 启动机器人 | `.\.venv\Scripts\python.exe run.py` 或双击 `start.bat` | `run.py` → `app/bot.py` |
| 启动前检查 .env | `.\.venv\Scripts\python.exe tools\check_env.py` | `tools/check_env.py` → `app/config.py` |
| 跑测试 | `.\.venv\Scripts\python.exe -m pytest` | `tests/` |
| 重建快捷方式 | `powershell -ExecutionPolicy Bypass -File tools\make_shortcut.ps1` | `tools/make_shortcut.ps1` |
| 生成图标 | `.\.venv\Scripts\python.exe tools\make_icon_v2.py` | `tools/make_icon_v2.py` |
| 后台启动（本机代理） | `.\.venv\Scripts\python.exe tools\run_background.py` | `tools/run_background.py` |
| 广播发送工具 | `.\.venv\Scripts\python.exe tools\relay_ad_3s.py [--send]` | `tools/relay_ad_3s.py`（默认 dry-run） |

## 关键源码职责

| 文件 | 职责 |
| --- | --- |
| `run.py` | 单实例锁与启动入口 |
| `app/bot.py` | Bot / Dispatcher / 命令菜单 / 启动流程 |
| `app/config.py` | `.env` 配置（pydantic-settings） |
| `app/db/database.py`、`app/db/repo.py` | aiosqlite 连接与业务 SQL |
| `app/handlers/` | 私聊用户、群管理、超级管理员处理器 |
| `app/services/` | 群管、防刷、验证、发卡、支付、工单、广播、定时推送 |
| `app/web/server.py` | 支付回调 HTTP 服务（HMAC 验签） |
| `schema.sql` | SQLite 建表（幂等） |

## 运行前提与边界

- `.env` 必须含 `BOT_TOKEN` 与 `ADMIN_IDS`；真实 token 不得进入仓库。
- 群管理需要把机器人设为管理员并授予删除消息、封禁用户权限。
- 数据落本地 `data/bot.db`（WAL）；`data/` 属本机运行状态，上传前必须排除。
- 依赖版本锁定于 `requirements.txt`，不要随意升级 aiogram（3.34 与 Python 3.12 pydantic 存在 import 崩溃）。
- 分发包使用内置 `runtime\python`，不需要系统 Python；`start.bat` 会自动识别。
