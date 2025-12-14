@echo off
for /d %%V in (*_venv) do (
    CALL "%%V\Scripts\activate.bat"
    goto :eof
)
:eof