@echo off
setlocal
set "PLAYER=%USERPROFILE%\.gemini\config\plugins\mira-paw\scripts\control.py"
set "PY=%USERPROFILE%\.mira-paw\runtime\Scripts\python.exe"
if not exist "%PLAYER%" goto missing
if not exist "%PY%" goto missing
"%PY%" -B -E -s "%PLAYER%"
if not errorlevel 1 exit /b 0
echo Please close Mira and restart Antigravity.
pause
exit /b 1
:missing
echo Run Install-Windows.cmd once before opening Mira.
pause
exit /b 1
