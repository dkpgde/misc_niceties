import sys

import pyperclip

def sort_inner_imports(line):
    clean_line = line.lstrip('#').strip()
    if not clean_line.startswith('from ') or ' import ' not in clean_line:
        return line

    prefix_part, separator, items_part = line.partition(' import ')
    
    if not items_part: 
        return line

    items = [item.strip() for item in items_part.split(',') if item.strip()]
    items.sort(key=lambda s: s.lower())
    
    return f"{prefix_part}{separator}{', '.join(items)}"

def get_root_module(clean_line):
    parts = clean_line.split()
    if not parts:
        return None
    
    if parts[0] == 'import':
        return parts[1].split('.')[0].split(',')[0].strip()
    elif parts[0] == 'from':
        return parts[1].split('.')[0]
    return None

def main():
    text = pyperclip.paste()
    if not text.strip():
        print("Clipboard is empty.")
        return

    lines = text.splitlines()
    
    builtins = []
    externals = []
    
    std_module_names = sys.stdlib_module_names

    for line in lines:
        original_line = line
        
        if not original_line.strip():
            continue

        line_with_sorted_imports = sort_inner_imports(original_line)
        
        clean_line = line_with_sorted_imports.lstrip('#').strip()
        root = get_root_module(clean_line)
        
        if not root:
            continue
        
        data = (root.lower(), line_with_sorted_imports)
        
        if root in std_module_names:
            builtins.append(data)
        else:
            externals.append(data)

    builtins.sort(key=lambda x: x[0])
    externals.sort(key=lambda x: x[0])

    output = []
    for _, original in builtins:
        output.append(original)
    
    if builtins and externals:
        output.append("")
        
    for _, original in externals:
        output.append(original)

    final_str = "\n".join(output)

    print("-" * 30)
    print(final_str)
    print("-" * 30)
    
    pyperclip.copy(final_str)
    print("\n[Sorted imports copied to clipboard!]")

if __name__ == "__main__":
    main()