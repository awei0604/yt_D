@echo off
chcp 65001 >nul
cd /d "%~dp0"
title YouTube 影片下載器

set "PY_CMD="

python --version >nul 2>nul
if not errorlevel 1 (
    set "PY_CMD=python"
)

if "%PY_CMD%"=="" (
    py -3 --version >nul 2>nul
    if not errorlevel 1 (
        set "PY_CMD=py -3"
    )
)

if "%PY_CMD%"=="" (
    echo ==================================================
    echo  偵測到您的電腦尚未安裝 Python
    echo ==================================================
    echo.
    echo 本工具需要 Python 3.10 以上版本才能啟動本機網頁伺服器。
    echo.
    choice /C YN /M "是否使用 Windows 內建 winget 自動安裝官方 Python 3.12？"
    if errorlevel 2 (
        echo.
        echo 您也可以自行前往官網下載安裝：https://www.python.org/downloads/
        echo （安裝時請記得勾選 Add python.exe to PATH）
        pause
        exit /b 1
    )
    where winget >nul 2>nul
    if errorlevel 1 (
        echo [提示] 找不到 winget，即將為您開啟 Python 官方下載頁面...
        start "" "https://www.python.org/downloads/"
        pause
        exit /b 1
    )
    echo.
    echo 正在透過 winget 安裝官方 Python 3.12，請稍候...
    winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements
    echo.
    echo 安裝完成後，請關閉此視窗並重新雙擊執行 start.bat。
    pause
    exit /b 0
)

echo ==================================================
echo  正在啟動 YouTube 影片下載器...
echo  瀏覽器將自動開啟介面，關閉此視窗即可結束程式。
echo ==================================================
echo.

%PY_CMD% main.py

if errorlevel 1 (
    echo.
    echo [錯誤] 程式異常結束，請查看上方錯誤訊息。
    pause
)
