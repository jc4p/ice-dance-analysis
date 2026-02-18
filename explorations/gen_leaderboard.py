"""Generate TikTok leaderboard graphic for ice dancing judge bias."""

from PIL import Image, ImageDraw, ImageFont

# --- Data ---
COUNTRIES = [
    ("🇮🇹", "Italy",     "+0.97"),
    ("🇱🇹", "Lithuania", "+0.84"),
    ("🇫🇷", "France",    "+0.72"),
    ("🇺🇸", "USA",       "+0.67"),
    ("🇪🇸", "Spain",     "+0.66"),
    ("🇬🇧", "Britain",   "+0.63"),
    ("🇨🇦", "Canada",    "+0.57"),
]
SCORES = [0.97, 0.84, 0.72, 0.67, 0.66, 0.63, 0.57]

# --- Colors (heat scale: hotter = more bias) ---
BAR_COLORS = [
    "#FF0A2E",  # Italy - hottest red
    "#FF2A1F",  # Lithuania
    "#FF4C29",  # France
    "#FF6B35",  # USA
    "#FF7A3D",  # Spain
    "#FF8F47",  # Britain
    "#FFAB55",  # Canada - warm amber
]

BG_COLOR = "#0B0B1A"
TEXT_WHITE = "#FFFFFF"
TEXT_SECONDARY = "#8890A4"
TEXT_TERTIARY = "#5A6178"
ACCENT = "#FF3B52"

# --- Dimensions ---
W, H = 1080, 1080
PAD_L = 60
PAD_R = 110  # room for TikTok UI buttons (like/comment/share)
ROW_H = 85
BAR_H = 36
BAR_RADIUS = 8
FLAG_SIZE = 40

# Bar geometry
BAR_LEFT = 420
BAR_MAX_W = W - BAR_LEFT - PAD_R
SCORE_MAX = 1.0  # normalize bars against this

# --- Fonts ---
FONT_DIR = "/usr/share/fonts/truetype/lato/"
EMOJI_PATH = "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf"

font_title = ImageFont.truetype(FONT_DIR + "Lato-Black.ttf", 54)
font_subtitle = ImageFont.truetype(FONT_DIR + "Lato-Regular.ttf", 34)
font_country = ImageFont.truetype(FONT_DIR + "Lato-Bold.ttf", 32)
font_score = ImageFont.truetype(FONT_DIR + "Lato-Bold.ttf", 30)
font_footer = ImageFont.truetype(FONT_DIR + "Lato-Regular.ttf", 28)
font_stats = ImageFont.truetype(FONT_DIR + "Lato-Medium.ttf", 25)
font_emoji = ImageFont.truetype(EMOJI_PATH, 109)  # only valid size


def rounded_rect(draw, xy, fill, radius):
    """Draw a rounded rectangle."""
    x0, y0, x1, y1 = xy
    draw.rounded_rectangle(xy, radius=radius, fill=fill)


def render_flag(flag_char: str, target_size: int) -> Image.Image:
    """Render a flag emoji at the fixed 109px size, then scale down."""
    canvas = Image.new("RGBA", (160, 160), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    draw.text((0, 0), flag_char, font=font_emoji, embedded_color=True)
    # Find bounding box of non-transparent pixels
    bbox = canvas.getbbox()
    if bbox:
        cropped = canvas.crop(bbox)
        # Scale to target height, preserve aspect ratio
        aspect = cropped.width / cropped.height
        new_h = target_size
        new_w = int(new_h * aspect)
        return cropped.resize((new_w, new_h), Image.LANCZOS)
    return canvas.resize((target_size, target_size), Image.LANCZOS)


def main():
    img = Image.new("RGBA", (W, H), BG_COLOR)
    draw = ImageDraw.Draw(img)

    y = 50

    # --- Title ---
    draw.text((PAD_L, y), "BIAS SCORE", font=font_title, fill=TEXT_WHITE)
    y += 65

    # --- Subtitle ---
    draw.text(
        (PAD_L, y),
        "how much judges inflate their own country",
        font=font_subtitle,
        fill="#D8DCE6",
    )
    y += 60

    # --- Thin accent line ---
    draw.line([(PAD_L, y), (W - PAD_R, y)], fill=TEXT_TERTIARY, width=1)
    y += 30

    # --- Rows ---
    for i, ((flag, name, score_str), score, color) in enumerate(
        zip(COUNTRIES, SCORES, BAR_COLORS)
    ):
        row_y = y + i * ROW_H
        row_center_y = row_y + ROW_H // 2

        # Flag emoji
        flag_img = render_flag(flag, FLAG_SIZE)
        flag_x = PAD_L
        flag_y = row_center_y - flag_img.height // 2
        img.paste(flag_img, (flag_x, flag_y), flag_img)

        # Country name
        name_x = PAD_L + FLAG_SIZE + 30
        name_bbox = font_country.getbbox(name)
        name_h = name_bbox[3] - name_bbox[1]
        draw.text(
            (name_x, row_center_y - name_h // 2 - 4),
            name,
            font=font_country,
            fill=TEXT_WHITE,
        )

        # Score
        score_x = 310
        score_bbox = font_score.getbbox(score_str)
        score_h = score_bbox[3] - score_bbox[1]
        draw.text(
            (score_x, row_center_y - score_h // 2 - 3),
            score_str,
            font=font_score,
            fill=TEXT_WHITE,
        )

        # Bar
        bar_w = int((score / SCORE_MAX) * BAR_MAX_W)
        bar_y = row_center_y - BAR_H // 2
        rounded_rect(
            draw,
            (BAR_LEFT, bar_y, BAR_LEFT + bar_w, bar_y + BAR_H),
            fill=color,
            radius=BAR_RADIUS,
        )

    # --- Footer area ---
    footer_y = y + len(COUNTRIES) * ROW_H + 20

    # Thin line
    draw.line(
        [(PAD_L, footer_y), (W - PAD_R, footer_y)], fill=TEXT_TERTIARY, width=1
    )
    footer_y += 22

    # Reference text
    draw.text(
        (PAD_L, footer_y),
        "0 = no bias detected  |  higher = more inflation",
        font=font_footer,
        fill=TEXT_SECONDARY,
    )
    footer_y += 42

    # Stats
    draw.text(
        (PAD_L, footer_y),
        "7,830 scores  ·  63 judges  ·  27 countries  ·  2025-26 season",
        font=font_stats,
        fill=TEXT_TERTIARY,
    )

    # --- Save ---
    out_path = "output/leaderboard.png"
    img.save(out_path, "PNG")
    print(f"Saved to {out_path}")


if __name__ == "__main__":
    main()
