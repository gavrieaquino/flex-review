@echo off
rem Double-click before you queue. It opens the draft page, which fills itself in during champion select.
cd /d "%~dp0"
set PYTHONUTF8=1
.venv\Scripts\python.exe -m flexreview.live_draft
pause
