@echo off
rem Starter save-editoren til Esports Manager 2026 og aabner den i browseren.
rem Luk dette vindue (eller tryk Ctrl+C) for at stoppe editoren.
cd /d "%~dp0"
python editor.py
if errorlevel 1 pause
