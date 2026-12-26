@echo off
title 企业信用信息自动化查询工具
color 0F

echo ========================================================
echo         企业信用多源信息自动化查询与网页截图工具
echo ========================================================
echo.

python --version >nul 2>&1
if errorlevel 1 (
    echo [错误] 未检测到 Python 环境！
    echo 请先安装 Python 并勾选 Add Python to PATH。
    pause
    exit /b
)

python -c "import playwright" >nul 2>&1
if errorlevel 1 (
    echo [*] 正在检测并安装 Playwright 自动化组件...
    python -m pip install playwright -i https://mirrors.aliyun.com/pypi/simple/
)

echo [*] 环境检测正常，正在启动查询程序...
echo.
python "%~dp0run_credit_check.py"

pause
