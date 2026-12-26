@echo off
cd /d "%~dp0..\.."
python tools\freelance-radar\radar.py --open
if errorlevel 1 pause
