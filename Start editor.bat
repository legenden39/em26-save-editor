@echo off
rem Starts the EM26 Save Editor for Esports Manager 2026 and opens it in an app window.
rem Close the editor window (or press Ctrl+C here) to stop it.
cd /d "%~dp0"
python editor.py
if errorlevel 1 pause
