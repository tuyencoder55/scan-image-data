@echo off
title AI Doc Anh & Dien Google Sheet
echo ============================================================
echo      CONG CU AI DOC HINH ANH VA DIEN VAO GOOGLE SHEET
echo ============================================================
echo.
echo May nay truy cap tai:       http://localhost:8501
echo May khac trong mang LAN:    http://192.168.1.90:8501
echo ============================================================
echo.
cd /d "%~dp0"
python -m streamlit run app.py --server.address 0.0.0.0 --server.port 8501
pause
