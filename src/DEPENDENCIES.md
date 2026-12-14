# 依赖清单

## 运行时

- Windows x64 自包含包：Python 3.12.2（python.org 官方 Windows 安装副本，PSF License）
- SQLite：随 Python 标准库 `sqlite3`（Public Domain）

## 生产依赖（锁定版本见 requirements.txt）

| 包 | 版本 | 用途 | 许可证（上游） |
| --- | --- | --- | --- |
| aiogram | 3.22.0 | Telegram Bot 框架 | MIT |
| aiohttp | 3.12.15 | 异步 HTTP | Apache-2.0 |
| aiosqlite | 0.22.1 | 异步 SQLite | MIT |
| APScheduler | 3.11.3 | 定时推送 | MIT |
| pydantic | 2.11.10 | 配置/数据模型 | MIT |
| pydantic-settings | 2.16.4 | .env 配置加载 | MIT |
| python-dotenv | 1.2.4 | .env 文件解析 | BSD-3-Clause |
| tzdata | 2026.6 | 时区数据 | Apache-2.0 |

## 开发依赖（仅源码测试，不进入分发包）

- pytest 9.2.0、pytest-asyncio 1.5.0、ruff 0.17.6（按各自上游许可证）。

## 复原

```powershell
cd src
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```
