@echo off
chcp 65001 >nul
cd /d "%~dp0"

where python >nul 2>nul
if %errorlevel%==0 (
    python oneclick_fix.py
    goto end
)

where py >nul 2>nul
if %errorlevel%==0 (
    py -3 oneclick_fix.py
    goto end
)

echo 未检测到 Python 3，正在尝试使用 winget 自动安装 Python 3.12...
where winget >nul 2>nul
if %errorlevel%==0 (
    winget install -e --id Python.Python.3.12 --accept-source-agreements --accept-package-agreements
    echo 安装完成后请重新双击本文件！
) else (
    echo 请先安装 Python 3（安装时勾选 Add Python to PATH）：
    echo https://www.python.org/downloads/
    start https://www.python.org/downloads/
)

:end
pause
