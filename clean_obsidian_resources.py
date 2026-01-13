import os
import re
from pathlib import Path
from urllib.parse import unquote

RESOURCES_DIR_NAME = "_resources"
IMAGE_EXTENSIONS = {'.png', '.jpg', '.jpeg', '.gif', '.svg', '.webp', '.bmp', '.tiff'}

def get_referenced_images(root_path):
    referenced_files = set()
    
    md_img_pattern = re.compile(r'!\[.*?\]\((.*?)\)')
    
    html_img_pattern = re.compile(r'<img[^>]+src=["\'](.*?)["\']')
    
    wiki_embed_pattern = re.compile(r'!\[\[([^\]|]+)')

    wiki_link_pattern = re.compile(r'\[\[([^\]|]+)')

    for path in root_path.rglob('*.md'):
        try:
            with open(path, 'r', encoding='utf-8') as f:
                content = f.read()
            
                standard_links = md_img_pattern.findall(content) + html_img_pattern.findall(content)
                wiki_embeds = wiki_embed_pattern.findall(content)
                wiki_links = wiki_link_pattern.findall(content)
                
                all_wiki_refs = wiki_embeds + wiki_links

                for link in standard_links:
                    clean_link = unquote(link.split('#')[0].split('?')[0])
                    filename = os.path.basename(clean_link)
                    if filename:
                        referenced_files.add(filename)

                for link in all_wiki_refs:
                    filename = os.path.basename(link.strip())
                    if filename:
                        referenced_files.add(filename)
                        
        except Exception as e:
            print(f"Error reading {path}: {e}")

    return referenced_files

def move_images_to_resources(root_path, resources_path):
    print("\n" + "=" * 40)
    print(f"Scanning root directory for images to move to {RESOURCES_DIR_NAME}...")
    moved_count = 0
    
    for file_path in root_path.iterdir():
        if file_path.is_file() and file_path.suffix.lower() in IMAGE_EXTENSIONS:
            target_file = resources_path / file_path.name
            
            if target_file.exists():
                print(f"Skipping {file_path.name}: Already exists in {RESOURCES_DIR_NAME}")
                continue
                
            try:
                file_path.rename(target_file)
                print(f"Moved: {file_path.name}")
                moved_count += 1
            except OSError as e:
                print(f"Error moving {file_path.name}: {e}")
    
    if moved_count == 0:
        print("No new images found in root to move.")
    else:
        print(f"Successfully moved {moved_count} images.")
    print("=" * 40)

def clean_resources():
    target_dir = Path.cwd()
    resources_path = target_dir / RESOURCES_DIR_NAME
    
    if not resources_path.exists():
        print(f"Error: Directory '{RESOURCES_DIR_NAME}' not found in: {target_dir}")
        print("Make sure you are running this command from the parent folder of '_resources'.")
        return

    print(f"Scanning markdown files in: {target_dir}")
    referenced_images = get_referenced_images(target_dir)
    print(f"Found {len(referenced_images)} unique image references.")

    orphans = []
    for resource_file in resources_path.iterdir():
        if resource_file.is_file():
            if resource_file.name in referenced_images:
                continue
            
            decoded_name = unquote(resource_file.name)
            if decoded_name in referenced_images:
                continue

            orphans.append(resource_file)

    if not orphans:
        print("\nNo unreferenced files found. Directory is clean.")
    else:
        print(f"\nFound {len(orphans)} unreferenced files:")
        print("-" * 40)
        for orphan in orphans:
            print(f"[TO DELETE] {orphan.name}")
        print("-" * 40)

        try:
            confirm = input("Permanently delete these files? (y/n): ").strip().lower()
            if confirm == 'y':
                deleted_count = 0
                for orphan in orphans:
                    try:
                        orphan.unlink()
                        print(f"Deleted: {orphan.name}")
                        deleted_count += 1
                    except OSError as e:
                        print(f"Error deleting {orphan.name}: {e}")
                print(f"\nDeletion complete. {deleted_count} files deleted.")
            else:
                print("\nDeletion cancelled.")
        except KeyboardInterrupt:
            print("\nOperation cancelled.")
            return

    move_images_to_resources(target_dir, resources_path)

if __name__ == "__main__":
    clean_resources()