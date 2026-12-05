"""Generate crisp multi-resolution Bawaslu app icon and standalone emblem assets."""
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
SOURCE_LOGO = ROOT / "report_assets" / "logo-bawaslu-ri.png"
EMBLEM_OUT = ROOT / "report_assets" / "logo-bawaslu-emblem.png"
APP_ICON_OUT = ROOT / "report_assets" / "app_icon.png"
ICO_OUT = ROOT / "packaging" / "app.ico"
ICON_SIZES = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]


def _extract_emblem(logo_path=SOURCE_LOGO):
    logo = Image.open(logo_path).convert("RGBA")
    # The left portion (x=0..108) contains the ballot-box emblem; text starts around x=121.
    emblem_strip = logo.crop((0, 0, 108, logo.height))
    bbox = emblem_strip.getbbox()
    if not bbox:
        raise ValueError("Emblem Bawaslu tidak ditemukan pada sisi kiri logo-bawaslu-ri.png.")
    return emblem_strip.crop(bbox)


def _fit_centered(image, canvas_size, target_fraction):
    canvas = Image.new("RGBA", (canvas_size, canvas_size), (0, 0, 0, 0))
    max_dim = max(1, round(canvas_size * target_fraction))
    scale = min(max_dim / image.width, max_dim / image.height)
    new_w = max(1, round(image.width * scale))
    new_h = max(1, round(image.height * scale))
    resized = image.resize((new_w, new_h), Image.Resampling.LANCZOS)
    x = (canvas_size - new_w) // 2
    y = (canvas_size - new_h) // 2
    canvas.alpha_composite(resized, (x, y))
    return canvas


def build_icons(
    source_logo=SOURCE_LOGO,
    emblem_out=EMBLEM_OUT,
    app_icon_out=APP_ICON_OUT,
    ico_out=ICO_OUT,
):
    emblem = _extract_emblem(source_logo)

    # 1. Standalone transparent 256x256 emblem for sidebar / kop surat
    emblem_canvas = _fit_centered(emblem, 256, target_fraction=0.84)
    emblem_out.parent.mkdir(parents=True, exist_ok=True)
    emblem_canvas.save(emblem_out, format="PNG")

    # 2. Modern 256x256 rounded-square white tile app icon (crisp on dark & light taskbars)
    # Render at 4x supersampled resolution (1024x1024) for anti-aliased borders.
    hi = 1024
    tile = Image.new("RGBA", (hi, hi), (0, 0, 0, 0))
    draw = ImageDraw.Draw(tile)
    margin = 32
    radius = 208
    draw.rounded_rectangle(
        [margin, margin, hi - margin - 1, hi - margin - 1],
        radius=radius,
        fill=(255, 255, 255, 255),
        outline=(214, 220, 229, 255),
        width=12,
    )
    emblem_layer = _fit_centered(emblem, hi, target_fraction=0.76)
    tile.alpha_composite(emblem_layer)
    app_icon = tile.resize((256, 256), Image.Resampling.LANCZOS)
    app_icon_out.parent.mkdir(parents=True, exist_ok=True)
    app_icon.save(app_icon_out, format="PNG")

    # 3. Multi-resolution Windows ICO
    ico_out.parent.mkdir(parents=True, exist_ok=True)
    frames = [tile.resize(sz, Image.Resampling.LANCZOS) for sz in ICON_SIZES]
    frames[-1].save(ico_out, format="ICO", append_images=frames[:-1], sizes=ICON_SIZES)
    return emblem_out, app_icon_out, ico_out


if __name__ == "__main__":
    e_out, a_out, i_out = build_icons()
    print(f"Generated:\n- {e_out}\n- {a_out}\n- {i_out}")
