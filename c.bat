@echo off
where code >nul 2>&1
if errorlevel 1 (
    echo VS Code's "code" command was not found on PATH.
    exit /b 1
)

start "" code --disable-gpu .
