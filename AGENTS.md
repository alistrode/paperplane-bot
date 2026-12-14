# 纸飞机机器人 · 仓库范围与上传规则

本仓库只承载纸飞机 Telegram 机器人的源码、文档与 Windows 自包含分发包。

## 边界

- 不提交个人 profile、`.env`、真实 BOT_TOKEN、`data/` 下的数据库与日志、网络代理配置、设备/用户私密状态或桌面快捷方式（`.lnk`）。`.gitignore` 已排除这些内容。
- 仓库与分发包只包含脱敏源码、测试、工具、文档与运行时；`src/` 是源码唯一来源，`release/` 中包内源码必须与 `PACKAGE.json` 记录的来源提交一致。
- 不在本仓库中写入其他项目的配置、进程、服务或私密资料。

## 分发规则

- `release/PaperPlaneBot-<version>-win10-x64.zip` 为自包含分发包（内置 Python 3.12 运行时与生产依赖），使用 Git LFS。
- 每个包同时提交 `.sha256`、`SHA256SUMS` 与 `PACKAGE.json`（版本、运行时、来源提交、源码文件哈希、是否含凭据）。
- 单文件超过 100 MB 必须走 LFS 或 Release 附件，禁止直接作为普通 Git 对象提交。

## 构建与验证

- 源码：`cd src`，按 README 使用 `.venv` 或 `python -m venv .venv`；测试：`.\.venv\Scripts\python.exe -m pytest`。
- 打包：把 `src/` 内容与 `runtime/python/` 放入包目录，按 `release/PACKAGE.json` 生成，压缩为 zip 后计算 SHA256。

## 发布

- 默认分支 `main`；发布后同步 `alistrode/project-index` 与组织项目导航，保持分发形态 / 上传进度描述与实际一致。
