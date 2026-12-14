# 分发包

| 文件 | 说明 |
| --- | --- |
| `PaperPlaneBot-1.0.0-win10-x64.zip` | Windows x64 自包含分发包：内置 Python 3.12.2 运行时、生产依赖与完整源码 |
| `PaperPlaneBot-1.0.0-win10-x64.zip.sha256` | 包 SHA256（`sha256sum` 格式） |
| `SHA256SUMS` | 分发包与清单校验值 |
| `PACKAGE.json` | 版本、运行时、来源提交、源码文件哈希、是否含凭据 |

## 安装与运行

1. 解压 zip 到任意目录（建议路径不含空格）。
2. 双击 `start.bat`；首次运行会从 `.env.example` 创建 `.env` 并打开记事本，填写 `BOT_TOKEN` 与 `ADMIN_IDS`。
3. 保存并关闭记事本，同一个窗口会校验配置并启动机器人。

需要本机能访问 Telegram；群管理需要把机器人设为管理员并授予删除消息、封禁用户权限。

分发包不包含真实 token、数据库、日志、网络代理配置或桌面快捷方式。首次运行会在包目录下创建 `data/`。

## 校验

```powershell
Get-FileHash .\PaperPlaneBot-1.0.0-win10-x64.zip -Algorithm SHA256
Get-Content .\PaperPlaneBot-1.0.0-win10-x64.zip.sha256
```

包 SHA256：`910f7e839508620d34cc5ef0b28f7f30720b0b577caf3354243d30e7eba0e8c5`

## 来源

源码提交：`3897003121c3a6adca96e1c2fc5d2b192dbacc4c`（仓库 `src/`）。包内非运行时文件与该提交的 `src/` 逐字节一致（82 个文件），清单见 `PACKAGE.json`。
