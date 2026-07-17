# Misc niceties

Small Windows and Python helpers I use for common command-line and file-management tasks.

## Scripts

| Script | Purpose |
| --- | --- |
| `a.bat` | Opens the current folder in Antigravity with GPU acceleration disabled. Set `ANTIGRAVITY_EXE` to the full path of `Antigravity.exe` first. |
| `c.bat` | Opens the current folder in VS Code with GPU acceleration disabled. Requires the `code` command on `PATH`. |
| `activate.bat` | Activates the first virtual environment in the current folder whose name ends in `_venv`. |
| `vmd.bat` | Activates that environment and keeps the command prompt open. |
| `sort_imports.py` / `si.bat` | Sorts Python imports from the clipboard and copies the result back. Requires `pyperclip`. |
| `clean_obsidian_resources.py` / `oclean.bat` | Organizes referenced images under `_resources` and offers to delete unreferenced images. |
| `spacenames.bat` | Replaces dashes and underscores in filenames with spaces after confirmation. |

## Setup

Use Python 3.10 or newer and install the only third-party dependency:

```powershell
python -m pip install pyperclip
```

Run folder-oriented helpers from the folder you want them to act on. Review the file list carefully before confirming deletion in `oclean.bat` or renaming in `spacenames.bat`.
