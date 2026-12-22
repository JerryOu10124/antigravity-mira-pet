@echo off
setlocal
pushd "%~dp0"
where py.exe >nul 2>nul
if errorlevel 1 (
    python -B setup_pet.py
) else (
    py -3 -B setup_pet.py
)
set "RC=%errorlevel%"
popd
pause
exit /b %RC%
