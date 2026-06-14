import os
from pathlib import Path

# Root path is dynamically found below

# Or if we want to be even more robust, we can look for a marker
def find_root(current_path, marker='settings.db'):
    for parent in [current_path] + list(current_path.parents):
        if (parent / marker).exists() or (parent / 'Balls').exists():
            return parent
    return current_path # Fallback

PROJECT_ROOT = find_root(Path(__file__).resolve().parent)

BALLS_DIR = PROJECT_ROOT / 'Balls'
PLACEHOLDER_PATH = BALLS_DIR / 'Placeholder' / 'Placeholder.png'
DB_PATH = PROJECT_ROOT / 'settings.db'

# For temporary files
TEMP_DIR = PROJECT_ROOT / 'temp'
TEMP_DIR.mkdir(exist_ok=True)

print(f"[Config] Project Root: {PROJECT_ROOT}")
print(f"[Config] Balls Dir: {BALLS_DIR}")
print(f"[Config] DB Path: {DB_PATH}")
