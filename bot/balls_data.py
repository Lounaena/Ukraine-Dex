import os
from config import BALLS_DIR, PLACEHOLDER_PATH

# Convert Path objects to strings for compatibility with os.path.join if needed, 
# although os.path.join handles Path objects in modern Python.
BALLS_DIR = str(BALLS_DIR)
PLACEHOLDER_PATH = str(PLACEHOLDER_PATH)

import os

def resolve_ball_image(ball_name: str) -> tuple[str, bool, bool]:
    """
    Try image filenames in priority order:
      1. "{name} Ball.png"
      2. "{name} Balls.png"
      3. "{name} ball.png"
      4. "{name} balls.png"
      --- Proper art found above (needs_art=False, is_placeholder=False) ---
      5. "{name}.png" (City name only / Flag) -> (needs_art=True, is_placeholder=False)
      6. Placeholder (needs_art=True, is_placeholder=True)
    Returns (image_path, needs_art, is_placeholder).
    """
    base_name = ball_name[6:] if ball_name.startswith("Shiny ") else ball_name
    
    proper_shiny_candidates = [
        f"{ball_name} Ball.png",
        f"{ball_name} Balls.png",
        f"{ball_name} ball.png",
        f"{ball_name} balls.png",
    ]
    
    # Try proper shiny art first if it's a shiny
    if ball_name != base_name:
        for filename in proper_shiny_candidates:
            path = os.path.join(BALLS_DIR, filename)
            if os.path.exists(path):
                return path, False, False

    proper_candidates = [
        f"{base_name} Ball.png",
        f"{base_name} Balls.png",
        f"{base_name} ball.png",
        f"{base_name} balls.png",
    ]
    
    # Try proper art first
    for filename in proper_candidates:
        path = os.path.join(BALLS_DIR, filename)
        if os.path.exists(path):
            return path, False, False
            
    # Fallback to city name only (usually a flag)
    # needs_art=True (shows button), is_placeholder=False (no hint)
    fallback_path = os.path.join(BALLS_DIR, f"{base_name}.png")
    if os.path.exists(fallback_path):
        return fallback_path, True, False
        
    # Generic placeholder: needs_art=True, is_placeholder=True (shows hint)
    return PLACEHOLDER_PATH, True, True
