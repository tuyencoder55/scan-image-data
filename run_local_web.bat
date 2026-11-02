@echo off
title Chay Web App (Ban Vercel - FastAPI)
echo ============================================================
echo      CONG CU AI DOC HINH ANH VA DIEN VAO GOOGLE SHEET
echo      (Phien ban Web Vercel - FastAPI)
echo ============================================================
echo.
echo Dang khoi dong Web Server tai: http://localhost:8000
echo.
cd /d "%~dp0"
python -m uvicorn api.index:app --reload --port 8000
pause
