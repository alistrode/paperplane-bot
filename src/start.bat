@echo off
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
cd /d "%~dp0"

set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" if exist "runtime\python\python.exe" set "PY=runtime\python\python.exe"
if not exist "%PY%" (
    echo [ERROR] 缺少运行时：请先执行 python -m venv .venv，或使用内置 runtime 的分发包
    pause
    exit /b 1
)

if not exist ".env" (
    echo [首次运行] 没有 .env，已从模板创建。
    echo 请在打开的记事本里填好 BOT_TOKEN 和 ADMIN_IDS，保存并关闭记事本。
    copy /y ".env.example" ".env" >nul
    notepad ".env"
)

"%PY%" "tools\check_env.py"
if errorlevel 1 (
    pause
    exit /b 1
)

echo.
echo 正在启动纸飞机机器人……关闭这个窗口即停止。
echo.
"%PY%" run.py
echo.
echo 机器人已停止。
pause
