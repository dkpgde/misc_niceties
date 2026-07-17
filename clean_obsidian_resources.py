import os
import re
import shutil
from pathlib import Path
from urllib.parse import unquote

# Configuration
RESOURCES_DIR_NAME = "_resources"
IMAGE_EXTENSIONS = {'.png', '.jpg', '.jpeg', '.gif', '.svg', '.webp', '.bmp', '.tiff'}

def normalize_filename(name):
    """
    Normalizes a filename for comparison:
    1. Unquotes URL encoding (Space%20Name -> Space Name)
    2. Strips whitespace
    3. Replaces non-breaking spaces (\u00A0) with normal spaces
    4. Lowercases
    """
    return unquote(name).strip().replace('\u00A0', ' ').lower()

def get_image_location_map(root_path):
    """
    Scans all MD files and maps referenced images to the relative folder
    of the referencing file. Uses "Deepest Path" logic.
    """
    image_map = {}

    # Regex Patterns
    md_img_pattern = re.compile(r'!\[.*?\]\((.*?)\)')
    html_img_pattern = re.compile(r'<img[^>]+src=["\'](.*?)["\']')
    wiki_embed_pattern = re.compile(r'!\[\[([^\]|]+)')
    wiki_link_pattern = re.compile(r'\[\[([^\]|]+)')

    for md_file in root_path.rglob('*.md'):
        if RESOURCES_DIR_NAME in md_file.parts:
            continue

        try:
            with open(md_file, 'r', encoding='utf-8') as f:
                content = f.read()

                # Collect all matches
                matches = (
                    md_img_pattern.findall(content) +
                    html_img_pattern.findall(content) +
                    wiki_embed_pattern.findall(content) +
                    wiki_link_pattern.findall(content)
                )

                # Determine the relative folder structure
                relative_parent = md_file.parent.relative_to(root_path)

                for link in matches:
                    # Clean the link to get the raw filename
                    clean_link = link.split('#')[0].split('?')[0] # Remove anchors/queries
                    filename = os.path.basename(clean_link)

                    if not filename:
                        continue

                    # Store using Normalized Key for robust lookup
                    norm_key = normalize_filename(filename)

                    # Logic: Deepest Path Wins
                    # If this filename was already seen, check if current path is deeper
                    if norm_key not in image_map:
                        image_map[norm_key] = relative_parent
                    else:
                        current_path = image_map[norm_key]
                        if len(relative_parent.parts) > len(current_path.parts):
                            image_map[norm_key] = relative_parent

        except Exception as e:
            print(f"Error reading {md_file}: {e}")

    return image_map

def find_target_folder(filename, image_map):
    """
    Looks up the filename in the map using the normalized key.
    """
    key = normalize_filename(filename)
    return image_map.get(key)

def organize_existing_resources(root_path, resources_path, image_map):
    """
    Moves files currently inside _resources to their correct subfolder.
    """
    print(f"\nScanning {RESOURCES_DIR_NAME} for structural reorganization...")
    organized_count = 0

    current_files = list(resources_path.rglob('*'))

    for file_path in current_files:
        if file_path.is_file() and file_path.suffix.lower() in IMAGE_EXTENSIONS:

            target_subfolder = find_target_folder(file_path.name, image_map)

            if target_subfolder:
                target_dir = resources_path / target_subfolder
                target_file = target_dir / file_path.name

                if file_path == target_file:
                    continue

                target_dir.mkdir(parents=True, exist_ok=True)

                try:
                    if target_file.exists():
                        continue
                    file_path.rename(target_file)
                    organized_count += 1
                except OSError as e:
                    print(f"Error moving {file_path.name}: {e}")
            else:
                # Optional: Print warnings for files that STAY in root
                if file_path.parent == resources_path:
                    print(f"  [Warning] Unreferenced file staying in root: {file_path.name}")

    # Cleanup empty directories
    for dirpath, _, _ in os.walk(resources_path, topdown=False):
        if dirpath == str(resources_path):
            continue
        try:
            os.rmdir(dirpath)
        except OSError:
            pass

    print(f"Reorganized {organized_count} files into structured folders.")

def ingest_root_images(root_path, resources_path, image_map):
    """
    Moves images from Root -> _resources/(subfolder).
    """
    print("\n" + "=" * 40)
    print(f"Scanning root directory for images to ingest...")
    moved_count = 0

    for file_path in root_path.iterdir():
        if file_path.is_file() and file_path.suffix.lower() in IMAGE_EXTENSIONS:

            target_subfolder = find_target_folder(file_path.name, image_map)

            if target_subfolder:
                target_dir = resources_path / target_subfolder
            else:
                target_dir = resources_path
                print(f"  [Unknown Reference] Moving to root of _resources: {file_path.name}")

            target_dir.mkdir(parents=True, exist_ok=True)
            target_file = target_dir / file_path.name

            if target_file.exists():
                print(f"Skipping {file_path.name}: Already exists in target.")
                continue

            try:
                file_path.rename(target_file)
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
        return

    print(f"Scanning markdown files in: {target_dir}")
    image_map = get_image_location_map(target_dir)
    print(f"Found {len(image_map)} unique image references.")

    # Identify Orphans
    orphans = []
    for resource_file in resources_path.rglob('*'):
        if resource_file.is_file() and resource_file.suffix.lower() in IMAGE_EXTENSIONS:
            if find_target_folder(resource_file.name, image_map) is not None:
                continue
            orphans.append(resource_file)

    # Handle Deletion
    if not orphans:
        print("\nNo unreferenced files found. Directory is clean.")
    else:
        print(f"\nFound {len(orphans)} unreferenced files:")
        print("-" * 40)
        for orphan in orphans:
            print(f"[TO DELETE] {orphan.relative_to(resources_path)}")
        print("-" * 40)

        try:
            confirm = input("Permanently delete these files? (y/n): ").strip().lower()
            if confirm == 'y':
                deleted_count = 0
                for orphan in orphans:
                    try:
                        orphan.unlink()
                        deleted_count += 1
                    except OSError as e:
                        print(f"Error deleting {orphan.name}: {e}")
                print(f"\nDeletion complete. {deleted_count} files deleted.")
            else:
                print("\nDeletion cancelled.")
        except KeyboardInterrupt:
            print("\nOperation cancelled.")
            return

    # Execute Reorganization
    organize_existing_resources(target_dir, resources_path, image_map)

    # Execute Ingestion
    ingest_root_images(target_dir, resources_path, image_map)

if __name__ == "__main__":
    clean_resources()
