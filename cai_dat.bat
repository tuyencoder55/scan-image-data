@echo off
title Cai dat thu vien cho Tool AI
echo ============================================================
echo      DANG CAI DAT CAC THU VIEN CHO MAY TINH MOI
echo ============================================================
echo.
python --version >nul 2>&1
if errorlevel 1 (
    echo [LOI] May tinh nay chua cai Python hoac chua tich 'Add Python to PATH'!
    echo Vui long vao https://www.python.org/downloads/ tai va cai Python truoc.
    echo Nho tich chon vao muc: 'Add python.exe to PATH' khi cai dat.
    echo.
    pause
    exit /b
)

echo Python da duoc cai dat. Dang tai cac thu vien can thiet...
echo.
cd /d "%~dp0"
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

echo.
echo ============================================================
echo      DA CAI DAT HOAN TAT! 
echo      Ban co the nhap dup chuot vao file 'run_tool.bat' de chay.
echo ============================================================
echo.
pause
