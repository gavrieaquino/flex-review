@echo off
rem Double-click after a session: pulls your new flex games and makes the review and poster for the latest one,
rem and refreshes the team summary.
cd /d "%~dp0"
set PYTHONUTF8=1
.venv\Scripts\python.exe pull_stack.py 20 || goto end
.venv\Scripts\python.exe game_report.py || goto end
.venv\Scripts\python.exe team_summary.py || goto end
.venv\Scripts\python.exe practice.py
start "" reports\private
:end
pause
