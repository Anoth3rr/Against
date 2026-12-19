@echo off
cd /d "%~dp0"
python -X utf8 -m arena serve --port 8765
if errorlevel 1 pause
