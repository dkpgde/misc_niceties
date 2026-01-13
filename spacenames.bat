0<0# : ^
''' 
@echo off
python "%~f0" %*
pause
exit /b 0
'''

import os
import sys

def rename_files():
    target_dir = os.getcwd()
    script_name = os.path.basename(__file__)
    
    print(f"TARGET DIRECTORY: {target_dir}")
    print("This will replace all dashes and underscores with spaces in this folder.")
    print("-" * 60)
    
    try:
        confirm = input("Are you sure? (y/n): ")
        if confirm.lower() != 'y':
            print("Operation cancelled.")
            return
    except KeyboardInterrupt:
        print("\nOperation cancelled.")
        return

    count = 0
    for filename in os.listdir('.'):
        if not os.path.isfile(filename):
            continue
            
        # Protect the script file itself
        if filename == script_name:
            continue

        new_name = filename.replace('-', ' ').replace('_', ' ')

        if new_name != filename:
            try:
                if os.path.exists(new_name):
                    print(f"[SKIP] Target exists: '{new_name}'")
                else:
                    os.rename(filename, new_name)
                    print(f"[OK]   '{filename}' -> '{new_name}'")
                    count += 1
            except OSError as e:
                print(f"[ERR]  '{filename}': {e}")
    
    print("-" * 60)
    print(f"Finished. Renamed {count} files.")

if __name__ == "__main__":
    rename_files()