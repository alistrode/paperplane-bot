# 纸飞机 · Telegram 全功能机器人

群管理 + 私聊客服工单 + 自助发卡 + 全员广播 / 定时推送，单文件 SQLite、无外部中间件，Windows 本机可直接跑。当前交付版本 **v1.0.0**。

- 运行时：Python 3.12（源码目录可使用 `.venv`；Windows 分发包内置 Python 3.12 运行时）
- 框架：aiogram 3.22（全异步、long polling）
- 存储：SQLite（WAL）· 会话状态在内存（重启后 FSM 重置，业务数据不丢）
- 支付：人工确认 + HMAC 回调接口（可接任意网关）

> 依赖已全部锁定在 `requirements.txt`。**不要随手升级 aiogram**：3.34 在 Python 3.12.2 上会因
> pydantic 的 `Tag` / `FailFast` 不可哈希而在 import 阶段崩溃（`TypeError: unhashable type: 'FailFast'`），
> 本机实测 3.22 稳定。

---

## 1. 三分钟跑起来

```powershell
cd <项目目录>
Copy-Item .env.example .env
notepad .env          # 填 BOT_TOKEN 和 ADMIN_IDS
.\.venv\Scripts\python.exe run.py
```

`.env` 最少填两项：

| 变量 | 说明 |
|---|---|
| `BOT_TOKEN` | BotFather 给的 token，形如 `123456789:AA...` |
| `ADMIN_IDS` | 你的数字 ID，多个用逗号分隔（找 @userinfobot 查） |

也可以双击 `start.bat` 启动（优先使用 `.venv`，没有则使用分发包内的 `runtime\python`）。

### 桌面快捷方式

本机桌面上的 **纸飞机机器人** 快捷方式是 Windows 可选的便捷入口（`.lnk` 属于本机运行配置，不进入仓库）：

- 首次双击会自动从模板创建 `.env` 并弹出记事本，填完 `BOT_TOKEN` / `ADMIN_IDS` 保存关闭，同一个窗口会继续校验并启动。
- 重复双击不会起两个轮询进程（`run.py` 有 Windows 文件锁，第二个实例会提示已在运行）。
- 快捷方式丢了或换电脑：`powershell -ExecutionPolicy Bypass -File tools\make_shortcut.ps1` 重建。
- 图标由 `python tools\make_icon_v2.py` 生成：绯红折纸版 `assets/paperplane_crimson.ico`，另附折纸机器人版 `assets/paperplane_robot.ico`；改图标后重建一次快捷方式即可。

### Windows 自包含分发包

组织仓库的 `release/` 提供 `PaperPlaneBot-1.0.0-win10-x64.zip`：解压后目录内有 `start.bat` 和 `runtime\python\`，无需另装 Python 或依赖。仍需要自己填写 `.env`，并保证本机能访问 Telegram。分发包不包含任何真实 token、数据库或日志。

启动成功会打印 `机器人 @xxx 启动`，并监听支付回调 `http://127.0.0.1:8081/payments/callback`。

### 第一次使用

1. 私聊机器人发 `/start`，进入主菜单。
2. 把它拉进群，**设为管理员**并勾选「删除消息、封禁用户」；否则群管理功能会提示缺权限。
3. 群里发 `/settings` 打开设置面板：欢迎、入群验证、反链接、防刷屏、违禁词、日志频道都在这里。
4. 私聊发 `/admin` 打开管理后台：上架商品、导入卡密、处理订单和工单、群发。

---

## 2. 功能清单

### 群管理

- 入群欢迎（`{name}` `{chat}` `{id}` `{count}` 占位符），入群验证（算术按钮 + 超时踢出）
- 违禁词（删除 / 警告 / 禁言 / 封禁四档动作，词表按群隔离）
- 反链接、反频道转发、防刷屏（N 秒 M 条，令牌桶）
- 警告累计，达到上限自动处罚并清零
- 封禁 / 解封 / 踢出 / 禁言 / 解禁 / 置顶 / 删消息 / 批量清理
- 管理日志推送到指定频道，`/report` 举报直达超管
- 自动拦截其他机器人入群（可在 `group/service.py` 关掉）

### 私聊客服

- `/support` 建工单，用户后续消息自动转达到客服会话
- 客服在工单消息上点「回复」，或直接回复转发的消息，即可回给用户
- 工单关闭双向同步；FAQ 关键词自动回复（优先于转达）
- 支持把客服会话设成内部群（`SUPPORT_CHAT_ID`）

### 自助发卡

- 商品上架 / 下架 / 删除，价格按分存储、按元展示
- 卡密一行一条批量导入，重复自动忽略，售出原子扣减（不会超卖）
- 下单 → 付款页 → 用户点「我已付款」→ 客服确认 → 自动发卡 → 用户 `/mykeys` 随时找回
- 库存不足时会先告知买家「已收款待补货」，不会把订单卡成已发货

### 广播与推送

- `/broadcast` 全员用户 / 所有群组，发送前预览确认，发送中实时进度
- `/push users +2h 内容` 定时推送，后台每 30 秒扫描一次
- 串行限速 + 429 自动重试；被拉黑用户自动标记，不重复打扰

---

## 3. 支付接口（留好的口子）

内置两种模式：

**A. 人工收款（默认）**：私聊 `/set payment_info 扫码转账，备注订单号`，用户下单后看到这段话，客服在后台点「确认收款并发货」。

**B. 网关回调**：设置 `PAYMENT_WEBHOOK_SECRET` 后，网关向

```
POST http://<host>:8081/payments/callback
X-Signature: hex(hmac_sha256(secret, raw_body))
Content-Type: application/json

{"order_no": "PP251211200001AB", "amount_cents": 990, "provider": "alipay", "external_id": "20251211001"}
```

服务端校验签名 → 校验金额 → 幂等标记已付 → 自动发卡。重复回调返回 `duplicate`，不会重复发卡。

自测签名：

```powershell
$body = '{"order_no":"PP...","amount_cents":990}'
$key  = [Text.Encoding]::UTF8.GetBytes($env:PAYMENT_WEBHOOK_SECRET)
$hmac = [Security.Cryptography.HMACSHA256]::new($key)
$sig  = [BitConverter]::ToString($hmac.ComputeHash([Text.Encoding]::UTF8.GetBytes($body))).Replace('-','').ToLower()
curl.exe -X POST http://127.0.0.1:8081/payments/callback -H "X-Signature: $sig" -H "Content-Type: application/json" -d $body
```

要接支付宝/Stripe/易支付：实现 `app/services/payments.py` 里的 `PaymentProvider` 协议（`create_checkout` + `verify_callback`），替换 `provider` 即可，业务层不用改。

> 回调默认只监听 `127.0.0.1`。网关在外网时改 `PAYMENT_WEBHOOK_HOST=0.0.0.0`，前面套 Nginx/Caddy 做 TLS 和 IP 白名单，不要把裸端口直接暴露公网。

---

## 4. 命令速查

### 用户（私聊）

| 命令 | 作用 |
|---|---|
| `/start` `/menu` | 主菜单 |
| `/shop` | 商店 |
| `/orders` | 我的订单 |
| `/mykeys` | 我的卡密 |
| `/support` `/ticket` | 建工单 / 查看工单 |
| `/closeticket` | 关闭自己的工单 |
| `/help` `/id` `/cancel` | 帮助 / ID / 取消当前输入 |

### 群成员 / 群管理员

| 命令 | 权限 | 作用 |
|---|---|---|
| `/rules` `/report` `/id` `/info` `/admin` | 成员 | 群规、举报、ID、用户信息、管理员列表 |
| `/ban` `/unban` `/kick` | 管理员 | 封禁 / 解封 / 踢出（回复消息或带 ID） |
| `/mute [30m]` `/unmute` | 管理员 | 禁言 / 解禁 |
| `/warn [原因]` `/warns` `/unwarn` `/resetwarns` | 管理员 | 警告体系 |
| `/pin` `/unpin` `/del` `/purge` | 管理员 | 消息管理 |
| `/settings` | 管理员 | 设置面板（按钮开关） |
| `/welcome on\|off` `/captcha on\|off` `/antilink on\|off` `/antiflood on\|off` | 管理员 | 功能开关 |
| `/setwelcome` `/setrules` | 管理员 | 欢迎语 / 群规（支持 HTML） |
| `/addword` `/delword` `/words` | 管理员 | 违禁词 |
| `/setwarnlimit 3` `/setmutetime 60` `/setflood 8 10` `/setlog -100xxx` | 管理员 | 参数配置 |

### 超级管理员（`ADMIN_IDS`）

| 命令 | 作用 |
|---|---|
| `/admin` `/stats` `/ahelp` | 面板 / 统计 / 命令帮助 |
| `/orders [status]` | 订单列表（默认 pending） |
| `/confirm 单号` `/deliver 单号` `/cancelorder 单号` | 履约 |
| `/products` `/addproduct` `/addkeys [编码]` `/delproduct 编码` | 商品与卡密 |
| `/tickets` `/ticket 编号` `/reply 编号 内容` `/close 编号` | 工单 |
| `/broadcast` | 群发（按钮选目标 → 输内容 → 确认） |
| `/push 目标 时间 内容` | 定时推送，时间写 `+2h` 或 `2026-12-11T20:00` |
| `/pushes` `/cancelpush 编号` | 查看 / 取消定时推送 |
| `/faqs` `/addfaq 关键词 \| 回答` `/delfaq 编号` | FAQ 自动回复 |
| `/set 键 值` `/get 键` | 全局配置（payment_info、shop_title…） |
| `/user ID` `/block ID` `/unblock ID` | 用户档案 / 拉黑 |

---

## 5. 目录结构

```
paperplane-bot/
├─ run.py                 启动入口
├─ schema.sql             SQLite 建表（幂等）
├─ .env.example           配置模板
├─ app/
│  ├─ bot.py              Bot / Dispatcher / 命令菜单 / 启动流程
│  ├─ config.py           pydantic-settings 读环境变量
│  ├─ texts.py            全部文案
│  ├─ keyboards.py        Inline 键盘
│  ├─ filters.py          超管 / 群管 / 客服群过滤器
│  ├─ middlewares.py      用户落库、封禁拦截、限流、群配置注入
│  ├─ db/
│  │  ├─ database.py      aiosqlite 连接 + 显式事务
│  │  └─ repo.py          全部 SQL
│  ├─ services/           moderation / antispam / captcha / shop
│  │                      payments / tickets / broadcast / scheduler
│  ├─ handlers/
│  │  ├─ private/         用户侧：start shop orders support
│  │  ├─ group/           群侧：service info admin antispam
│  │  ├─ admin/           超管：panel products orders broadcast tickets
│  │  └─ tickets_router.py 工单关闭（用户与客服共用）
│  └─ web/server.py       支付回调 HTTP 服务
└─ tests/                 39 个测试，含无网络端到端流程
```

数据只落一个文件：`data/bot.db`（WAL 模式，另有 `-wal`/`-shm`）。备份直接拷这三个文件，或停服后拷 `bot.db`。

---

## 6. 测试

```powershell
.\.venv\Scripts\python.exe -m pytest
```

覆盖：仓储层事务与发卡并发安全、限流桶、HTML 转义、HMAC 验签、广播计数、警告升级、
`/start`、下单支付确认发货、入群验证、设置开关、工单流转等。测试用假 Session，不联网。

---

## 7. 上生产前的检查

- [ ] `.env` 不进版本库（已在 `.gitignore`）；token 只放这里
- [ ] 配 `PAYMENT_WEBHOOK_SECRET`，否则回调接口拒绝所有请求（安全默认）
- [ ] 回调用反代 + TLS，限制来源 IP
- [ ] `data/` 定期备份；单实例运行（SQLite 不适合多进程同时写）
- [ ] 群管理机器人必须给「删除消息 + 封禁用户」权限
- [ ] 想接 webhook 模式替代长轮询时，改 `dp.start_polling` 为 `dp.start_webhook` 即可，业务层不用动

### 常驻运行（Windows）

用「任务计划程序」新建任务：触发器选登录时，操作选 `C:\Users\LiZheKang\Downloads\paperplane-bot\.venv\Scripts\python.exe`，参数 `run.py`，起始目录填项目根目录。

### 常驻运行（Linux VPS）

```ini
# /etc/systemd/system/paperplane.service
[Unit]
Description=PaperPlane Telegram Bot
After=network-online.target

[Service]
WorkingDirectory=/opt/paperplane-bot
ExecStart=/opt/paperplane-bot/.venv/bin/python run.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

---

## 8. 仓库结构与上传边界

- `src/`：完整源码、测试、工具与文档；`release/`：Windows x64 自包含分发包、SHA256 校验与 `PACKAGE.json` 清单。
- **不进入仓库/分发包**：`.env`（真实 `BOT_TOKEN`）、`data/`（`bot.db`、运行日志、网络代理配置、锁文件/pid）、`.venv/`（本机虚拟环境）、`__pycache__`、`.pytest-*`、`.ruff_cache`。
- 首次运行会在本地生成 `data/`，`start.bat` 会从 `.env.example` 创建 `.env`。
- 分发包内源码与 `PACKAGE.json` 中的来源提交一致；`release/SHA256SUMS` 可复核包文件。
- 发布后同步 `alistrode/project-index` 与组织项目导航。
