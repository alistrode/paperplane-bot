# 纸飞机机器人 · PaperPlane Bot

Telegram 全功能机器人：群管理 + 私聊客服工单 + 自助发卡 + 全员广播 / 定时推送，单文件 SQLite、无外部中间件，Windows 本机可直接跑。

版本：v1.0.0（首次组织收录）

## 仓库结构

| 路径 | 内容 |
| --- | --- |
| [src/](src/) | 完整源码、测试、工具与文档；使用说明见 [src/README.md](src/README.md) |
| [release/](release/) | Windows x64 自包含分发包（内置 Python 3.12 与生产依赖）、SHA256 与 PACKAGE.json |

## 分发

- `release/PaperPlaneBot-1.0.0-win10-x64.zip`（同一文件也发布在 [Releases](https://github.com/alistrode/paperplane-bot/releases)）：解压后双击 `start.bat`；首次运行会从 `.env.example` 创建 `.env`，填写 `BOT_TOKEN` 与 `ADMIN_IDS` 后启动。需本机可访问 Telegram。
- 校验：`release/SHA256SUMS`；包清单：`release/PACKAGE.json`。
- 源码运行：`cd src` 后按 [src/README.md](src/README.md) 使用 `.venv` 或系统 Python 安装依赖。

## 上传边界

`.env`、`data/`（数据库、日志、代理配置）、`.venv/`、缓存目录与桌面快捷方式不进入仓库和分发包。仓库与分发包不包含任何真实 token、聊天数据或用户私密状态。

## 来源与依赖

独立实现；使用 aiogram 3.22.0、aiohttp、aiosqlite、APScheduler、pydantic-settings、python-dotenv 等依赖，版本锁定见 [src/requirements.txt](src/requirements.txt)，依赖说明见 [src/DEPENDENCIES.md](src/DEPENDENCIES.md)。当前仓库未附开源许可证；第三方依赖遵循各自原始许可证。

## 组织约定

本仓库遵循 `alistrode` 组织的上传规则：只承载源码、文档与自包含分发包；已有运行包随源码交付且源码匹配当前版本；不提交个人配置、日志、密钥或私密状态；大文件走 Git LFS 或 Release 附件；发布后同步项目索引与组织导航。详见 [AGENTS.md](AGENTS.md)。
