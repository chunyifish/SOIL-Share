@echo off
chcp 65001 >nul
cd /d "%~dp0"
where pythonw >nul 2>nul
if %errorlevel%==0 (
    start "" pythonw "%~dp0ClassDropR2.pyw"
) else (
    python "%~dp0app.py"
)
