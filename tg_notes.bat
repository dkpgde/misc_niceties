@echo off
setlocal

py -3 "%~dp0telegram_json_to_notes.py"
set "EXIT_CODE=%ERRORLEVEL%"

echo.
if not "%EXIT_CODE%"=="0" (
    echo One or more files failed. Failed JSON files were not deleted.
) else (
    echo Conversion completed successfully.
)

pause
exit /b %EXIT_CODE%
