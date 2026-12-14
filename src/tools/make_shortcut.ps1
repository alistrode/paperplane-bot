# 在桌面创建（或重建）纸飞机机器人快捷方式
# 用法：powershell -ExecutionPolicy Bypass -File tools\make_shortcut.ps1
$ErrorActionPreference = 'Stop'

$project = Split-Path -Parent $PSScriptRoot
$desktop = [Environment]::GetFolderPath('Desktop')
$lnk = Join-Path $desktop '纸飞机机器人.lnk'
$start = Join-Path $project 'start.bat'
$icon = Join-Path $project 'assets\paperplane_crimson.ico'

if (-not (Test-Path $start)) { throw "找不到 $start" }
if (-not (Test-Path $icon)) { throw "找不到图标 $icon，先运行 python tools\make_icon.py" }

$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($lnk)
$shortcut.TargetPath = $start
$shortcut.WorkingDirectory = $project
$shortcut.IconLocation = "$icon,0"
$shortcut.Description = '启动纸飞机 Telegram 机器人（群管理 / 客服发卡 / 广播推送）'
$shortcut.WindowStyle = 1
$shortcut.Save()

Write-Host "已创建：$lnk"
Write-Host "目标：$start"
