@echo off
rem Double-click after a session: pulls your new flex games and makes the review and poster for the latest one,
rem and refreshes the team summary and the page for the whole team (flex_review.html).
cd /d "%~dp0"
set PYTHONUTF8=1
.venv\Scripts\python.exe -m flexreview.pull_stack 20 || goto end
.venv\Scripts\python.exe -m flexreview.game_report || goto end
.venv\Scripts\python.exe -m flexreview.team_summary || goto end
.venv\Scripts\python.exe -m flexreview.team_page || goto end
.venv\Scripts\python.exe -m flexreview.practice
start "" reports\private
:end
pause
