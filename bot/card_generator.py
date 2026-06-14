import os
import math
import traceback
from PIL import Image, ImageDraw, ImageFont, ImageFilter

# Resolve font directory relative to THIS file, regardless of working directory
_FONT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")

def get_premium_font(size, bold=True):
    """Load a TrueType font at the given pixel size.
    Tries bundled Montserrat first, then system fonts, then PIL's scalable default."""
    candidates = []

    # 1. Bundled Montserrat
    bundled = "Montserrat-Bold.ttf" if bold else "Montserrat-Regular.ttf"
    candidates.append(os.path.join(_FONT_DIR, bundled))

    # 2. Windows system fonts
    if os.name == "nt":
        windir = os.environ.get("WINDIR", r"C:\Windows")
        fonts = os.path.join(windir, "Fonts")
        if bold:
            candidates += [
                os.path.join(fonts, "arialbd.ttf"),
                os.path.join(fonts, "segoeuib.ttf"),
                os.path.join(fonts, "verdanab.ttf"),
            ]
        else:
            candidates += [
                os.path.join(fonts, "arial.ttf"),
                os.path.join(fonts, "segoeui.ttf"),
                os.path.join(fonts, "verdana.ttf"),
            ]

    # 3. Bare filenames (may be on PATH)
    candidates += ["arialbd.ttf", "arial.ttf", "DejaVuSans-Bold.ttf", "DejaVuSans.ttf"]

    for path in candidates:
        try:
            font = ImageFont.truetype(path, size)
            return font
        except Exception:
            continue

    # 4. Last resort: PIL's built-in scalable default (Pillow ≥ 10 supports size arg)
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        pass

    # 5. Absolute fallback — tiny bitmap, but better than crashing
    print(f"[card_generator] WARNING: All font paths failed for size={size} bold={bold}. Using bitmap default.")
    return ImageFont.load_default()


def generate_ball_card(ball_name, ball_img_path, output_path, rarity=10.0):
    WIDTH, HEIGHT = 700, 1000

    # ── 1. Background: dark radial gradient ──────────────────────────────────
    card = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 255))
    draw = ImageDraw.Draw(card)

    cx, cy = WIDTH / 2, HEIGHT / 2
    max_dist = math.sqrt(cx**2 + cy**2)
    for y in range(HEIGHT):
        for x in range(WIDTH):
            dist = math.sqrt((x - cx) ** 2 + (y - cy) ** 2)
            ratio = min(dist / max_dist, 1.0)
            r = int(10 + 20 * (1 - ratio))
            g = int(10 + 25 * (1 - ratio))
            b = int(60 + 80 * (1 - ratio))
            draw.point((x, y), fill=(r, g, b, 255))

    # ── 2. Diagonal mesh ─────────────────────────────────────────────────────
    for i in range(0, WIDTH + HEIGHT, 50):
        draw.line([(0, i), (i, 0)], fill=(255, 255, 255, 12), width=1)
        draw.line([(WIDTH - i, 0), (WIDTH, i)], fill=(255, 255, 255, 12), width=1)

    # ── 3. Holographic shimmer ────────────────────────────────────────────────
    shine = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    s_draw = ImageDraw.Draw(shine)
    for i in range(-400, WIDTH + 400, 280):
        s_draw.polygon(
            [(i, 0), (i + 55, 0), (i + 230, HEIGHT), (i + 175, HEIGHT)],
            fill=(255, 255, 255, 18),
        )
    card = Image.alpha_composite(card, shine)
    draw = ImageDraw.Draw(card)

    # ── 4. Centre halo glow ───────────────────────────────────────────────────
    HALO = 800
    halo = Image.new("RGBA", (HALO, HALO), (0, 0, 0, 0))
    h_draw = ImageDraw.Draw(halo)
    for i in range(HALO // 2):
        alpha = int(90 * (1 - (i / (HALO // 2)) ** 2))
        if alpha <= 0:
            break
        h_draw.ellipse([i, i, HALO - i, HALO - i], fill=(100, 150, 255, alpha))
    halo = halo.filter(ImageFilter.GaussianBlur(40))
    card.paste(halo, ((WIDTH - HALO) // 2, (HEIGHT - HALO) // 2 - 100), halo)

    # ── 5. Ball image ─────────────────────────────────────────────────────────
    IMG_MAX = 500          # max size for the ball art
    IMG_TOP  = 80          # top padding
    try:
        ball_img = Image.open(ball_img_path).convert("RGBA")
        ball_img.thumbnail((IMG_MAX, IMG_MAX), Image.Resampling.LANCZOS)

        # Shadow silhouette
        blur_r = 28
        pad = blur_r * 2
        shadow_canvas = Image.new(
            "RGBA", (ball_img.size[0] + pad, ball_img.size[1] + pad), (0, 0, 0, 0)
        )
        silhouette = ball_img.getchannel("A").point(lambda v: 200 if v > 0 else 0)
        shadow_color = Image.new("RGBA", ball_img.size, (0, 0, 0, 255))
        shadow_color.putalpha(silhouette)
        shadow_canvas.paste(shadow_color, (blur_r, blur_r), shadow_color)
        shadow_canvas = shadow_canvas.filter(ImageFilter.GaussianBlur(blur_r))

        bx = (WIDTH - ball_img.size[0]) // 2
        by = IMG_TOP
        card.paste(shadow_canvas, (bx - blur_r + 18, by - blur_r + 28), shadow_canvas)
        card.paste(ball_img, (bx, by), ball_img)
    except Exception:
        traceback.print_exc()

    # ── 6. Gold border ────────────────────────────────────────────────────────
    gold = (218, 165, 32, 255)
    draw.rectangle([15, 15, WIDTH - 15, HEIGHT - 15], outline=gold, width=12)
    draw.rectangle([27, 27, WIDTH - 27, HEIGHT - 27], outline=(255, 255, 255, 40), width=2)

    # ── 7. Bottom glassmorphism banner ────────────────────────────────────────
    BANNER_H   = 210
    BANNER_PAD = 50
    banner_y   = HEIGHT - BANNER_H - 90   # leaves room for rarity text below
    glass = Image.new("RGBA", (WIDTH - BANNER_PAD * 2, BANNER_H), (255, 255, 255, 35))
    g_draw = ImageDraw.Draw(glass)
    g_draw.rectangle(
        [0, 0, WIDTH - BANNER_PAD * 2 - 1, BANNER_H - 1],
        outline=(255, 255, 255, 110),
        width=3,
    )
    glass = glass.filter(ImageFilter.GaussianBlur(1))
    card.paste(glass, (BANNER_PAD, banner_y), glass)

    # ── 8. Typography ─────────────────────────────────────────────────────────

    # -- Ball name (large, centred in the banner) --
    title_size = 100
    max_name_width = WIDTH - 120
    while title_size >= 50:
        title_font = get_premium_font(title_size, bold=True)
        bbox = draw.textbbox((0, 0), ball_name, font=title_font)
        if (bbox[2] - bbox[0]) <= max_name_width:
            break
        title_size -= 5
    else:
        title_font = get_premium_font(50, bold=True)
        bbox = draw.textbbox((0, 0), ball_name, font=title_font)

    nw = bbox[2] - bbox[0]
    nh = bbox[3] - bbox[1]
    # Vertically centre in banner
    text_x = (WIDTH - nw) // 2
    text_y = banner_y + (BANNER_H - nh) // 2 - bbox[1]

    # Subtle text shadow
    draw.text((text_x + 3, text_y + 3), ball_name, font=title_font, fill=(0, 0, 0, 120))
    draw.text((text_x, text_y), ball_name, font=title_font, fill=(255, 255, 255, 255))

    # -- Rarity score (below the banner) --
    stat_font = get_premium_font(52, bold=True)
    rarity_text = f"RARITY SCORE: {rarity}"
    stat_bbox = draw.textbbox((0, 0), rarity_text, font=stat_font)
    stat_x = (WIDTH - (stat_bbox[2] - stat_bbox[0])) // 2
    stat_y = HEIGHT - 75
    draw.text((stat_x + 2, stat_y + 2), rarity_text, font=stat_font, fill=(0, 0, 0, 120))
    draw.text((stat_x, stat_y), rarity_text, font=stat_font, fill=gold)

    # -- Branding (top right) --
    brand_font = get_premium_font(30, bold=False)
    brand_text = "UKRAINEDEX COLLECTIBLE"
    brand_bbox = draw.textbbox((0, 0), brand_text, font=brand_font)
    bw = brand_bbox[2] - brand_bbox[0]
    draw.text((WIDTH - bw - 45, 45), brand_text, font=brand_font, fill=(255, 255, 255, 160))

    card.save(output_path, "PNG")
    return output_path
