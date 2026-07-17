@echo off
if not defined ANTIGRAVITY_EXE (
    echo Set ANTIGRAVITY_EXE to the full path of Antigravity.exe.
    exit /b 1
)

start "" "%ANTIGRAVITY_EXE%" --disable-gpu .
