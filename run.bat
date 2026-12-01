@echo off
rem Real Browser — تشغيل سريع على Windows
setlocal
cd /d "%~dp0."

rem أنشئ بيئة افتراضية وثبّت المتطلبات عند أول تشغيل
if not exist ".venv\Scripts\python.exe" (
    python -m venv .venv
    call .venv\Scripts\python.exe -m pip install --upgrade pip
    call .venv\Scripts\python.exe -m pip install -r requirements.txt
)

.venv\Scripts\python.exe browser.py
endlocal
