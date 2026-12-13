import io, math
from functools import lru_cache
from pathlib import Path
from typing import List, Sequence, Tuple

from PIL import Image, ImageDraw, ImageFilter

from og_images.config import (
    ACCENT,
    ACCENT_2,
    ACCENT_HOVER,
    AUTHOR_NAME_COLOR,
    AURORA_GLOWS,
    BG_PRIMARY,
    BOLT_BOX,
    BOLT_POINTS,
    BYLINE_DISC_SIZE,
    BYLINE_GAP,
    BYLINE_MAX_NAME_RATIO,
    BYLINE_NAME_SIZE,
    BYLINE_ABOVE_GAP,
    BYLINE_RIGHT_MARGIN,
    CAT_ASSET,
    CAT_FADE_PX,
    CAT_RIGHT_MARGIN,
    CAT_SHADOW_BLUR,
    CAT_SHADOW_DY,
    CAT_SHADOW_STRENGTH,
    CAT_TOP_Y,
    CAT_WIDTH,
    FONT_BRAND,
    FONT_MONO,
    FONT_TITLE,
    OG_HEIGHT,
    OG_WIDTH,
    PERSON_BOX,
    PERSON_STROKE_RATIO,
    PERSON_TARGET_HEIGHT,
    PERSON_VISUAL_HEIGHT,
    PERSON_VISUAL_WIDTH,
    SITE_DOMAIN,
    SITE_NAME,
    TEXT_MUTED,
    TEXT_PRIMARY,
    TITLE_BASE_SIZE,
    TITLE_FALLBACK_MAX_LINES,
    TITLE_FALLBACK_MIN_SIZE,
    TITLE_LINE_HEIGHT,
    TITLE_MAX_LINES,
    TITLE_MAX_WIDTH_RATIO,
    TITLE_MIN_SIZE,
    TITLE_COLOR,
)
from og_images.fonts import get_font


ASSETS_DIR = Path(__file__).resolve().parent / "assets"

def _lerp(c1, c2, t: float) -> Tuple[int, int, int]:
    """Interpolate two RGB colors channel-wise by factor t."""
    return tuple(int(round(a + (b - a) * t)) for a, b in zip(c1[:3], c2[:3]))

def _gradient_layer(size, c1, c2, angle_deg: float = 135.0) -> Image.Image:
    """Build an RGBA layer filled with a linear gradient along a CSS-style angle."""
    mask = Image.linear_gradient("L")
    mask = mask.rotate(180.0 - angle_deg, expand=True)
    mask = mask.resize(size, Image.BILINEAR)
    start = Image.new("RGBA", size, tuple(c1[:3]) + (255,))
    end = Image.new("RGBA", size, tuple(c2[:3]) + (255,))
    return Image.composite(end, start, mask)

@lru_cache(maxsize=8)
def _radial_alpha_tile(power: float) -> Image.Image:
    """Build a cached grayscale tile with radial falloff (1 - d) ** power."""
    size = 256
    half = (size - 1) / 2
    data = bytearray(size * size)
    idx = 0
    for y in range(size):
        dy = (y - half) / half
        dy2 = dy * dy
        for x in range(size):
            dx = (x - half) / half
            a = 1.0 - math.sqrt(dx * dx + dy2)
            data[idx] = int(min(max(a, 0.0) ** power, 1.0) * 255) if a > 0.0 else 0
            idx += 1
    return Image.frombytes("L", (size, size), bytes(data))

def _spot_layer(size, glow: dict) -> Image.Image:
    """Build a full-canvas RGBA layer holding one radial glow spot."""
    w, h = size
    rx = max(int(glow["rx"] * w), 1)
    ry = max(int(glow["ry"] * h), 1)
    cx, cy = glow["cx"] * w, glow["cy"] * h
    tile = _radial_alpha_tile(glow.get("power", 1.7)).resize((2 * rx, 2 * ry), Image.BILINEAR)
    amplitude = glow["a"]
    lut = [min(int(round(v * amplitude)), 255) for v in range(256)]
    mask = Image.new("L", size, 0)
    mask.paste(tile.point(lut), (int(cx - rx), int(cy - ry)))
    spot = Image.new("RGBA", size, tuple(glow["rgb"][:3]) + (255,))
    spot.putalpha(mask)
    return spot

def _glow_layer(size, glows: Sequence[dict]) -> Image.Image:
    """Composite radial glow spots onto a transparent layer."""
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    for glow in glows:
        layer = Image.alpha_composite(layer, _spot_layer(size, glow))
    return layer

def _draw_bolt(draw: ImageDraw.ImageDraw, cx: float, cy: float, height: float, color) -> None:
    """Draw the QuickNote lightning bolt glyph centered at a given point."""
    x0, y0, x1, y1 = BOLT_BOX
    k = height / (y1 - y0)
    bw, bh = (x1 - x0) * k, (y1 - y0) * k
    left, top = cx - bw / 2, cy - bh / 2
    pts = [(left + (px - x0) * k, top + (py - y0) * k) for px, py in BOLT_POINTS]
    draw.polygon(pts, fill=color)

@lru_cache(maxsize=4)
def _cat_source() -> Image.Image:
    """Load the bundled cat mascot cutout as a read-only RGBA image."""
    return Image.open(ASSETS_DIR / CAT_ASSET).convert("RGBA")

def _bottom_fade(cut: Image.Image, fade: int) -> Image.Image:
    """Fade alpha to zero across the bottom rows with a linear per-row ramp."""
    if fade <= 0:
        return cut
    fade = min(int(fade), cut.height)
    for i in range(fade):
        y = cut.height - fade + i
        factor = 1.0 - i / max(fade - 1, 1)
        row = cut.crop((0, y, cut.width, y + 1))
        row.putalpha(row.getchannel("A").point(lambda v: int(v * factor)))
        cut.paste(row, (0, y))
    return cut

@lru_cache(maxsize=8)
def _cat_cut(width: int, fade: int) -> Image.Image:
    """Return the cat cutout scaled to a pixel width with a faded bottom."""
    src = _cat_source()
    w = max(int(width), 1)
    h = max(int(round(w * src.height / src.width)), 1)
    cut = src.resize((w, h), Image.LANCZOS)
    return _bottom_fade(cut, fade)

def _paste_with_shadow(img: Image.Image, cut: Image.Image, x: float, y: float,
                       blur: float, dy: float, strength: float) -> None:
    """Paste a cutout with a soft drop shadow derived from its alpha."""
    blur = max(int(round(blur)), 2)
    alpha = cut.getchannel("A").point(lambda v: int(v * strength))
    black = Image.new("RGBA", cut.size, (0, 0, 0, 255))
    black.putalpha(alpha)
    pad = blur * 2
    halo = Image.new("RGBA", (cut.width + 2 * pad, cut.height + 2 * pad), (0, 0, 0, 0))
    halo.alpha_composite(black, (pad, pad))
    halo = halo.filter(ImageFilter.GaussianBlur(blur))
    img.alpha_composite(halo, (int(x - pad), int(y - pad + dy)))
    img.alpha_composite(cut, (int(x), int(y)))

def _draw_cat(img: Image.Image, s: float) -> None:
    """Draw the approved cat mascot floating in the top right corner."""
    cut = _cat_cut(int(round(CAT_WIDTH * s)), int(round(CAT_FADE_PX * s)))
    x = img.width - CAT_RIGHT_MARGIN * s - cut.width
    y = CAT_TOP_Y * s
    _paste_with_shadow(
        img,
        cut,
        x,
        y,
        blur=CAT_SHADOW_BLUR * s,
        dy=CAT_SHADOW_DY * s,
        strength=CAT_SHADOW_STRENGTH,
    )

def _draw_person(draw: ImageDraw.ImageDraw, gx: float, gy: float, size: float, color,
                 width: int) -> None:
    """Draw a stroke person glyph; (gx, gy) is the glyph's visual top-left."""
    k = size / PERSON_BOX
    x, y = gx - 4 * k, gy - 3 * k
    draw.ellipse([x + 8 * k, y + 3 * k, x + 16 * k, y + 11 * k], outline=color, width=width)
    draw.arc([x + 4 * k, y + 15 * k, x + 20 * k, y + 23 * k], start=180, end=360, fill=color, width=width)
    draw.line([x + 4 * k, y + 19 * k, x + 4 * k, y + 21 * k], fill=color, width=width)
    draw.line([x + 20 * k, y + 19 * k, x + 20 * k, y + 21 * k], fill=color, width=width)

def _paste_rounded(img: Image.Image, patch: Image.Image, box, radius: float) -> None:
    """Paste an RGBA patch into a box with rounded-corner masking."""
    mask = Image.new("L", patch.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        [0, 0, patch.width - 1, patch.height - 1], radius=radius, fill=255
    )
    img.paste(patch, (int(box[0]), int(box[1])), mask)

def _brand_row(img: Image.Image, x: float, y: float, chip_size: float,
               text: str, text_font) -> None:
    """Draw the brand row: gradient chip with bolt, glow and the site name."""
    chip = _gradient_layer((int(chip_size), int(chip_size)), ACCENT, ACCENT_2, 135.0)
    blur_r = chip_size * 0.30
    pad = int(blur_r * 2.2)
    halo = Image.new("RGBA", (int(chip_size) + 2 * pad, int(chip_size) + 2 * pad), (0, 0, 0, 0))
    halo.alpha_composite(chip, (pad, pad))
    halo = halo.filter(ImageFilter.GaussianBlur(blur_r))
    tinted = Image.new("RGBA", halo.size, ACCENT + (0,))
    tinted.putalpha(halo.getchannel("A").point(lambda a: int(a * 0.55)))
    img.alpha_composite(tinted, (int(x - pad), int(y - pad)))
    _paste_rounded(img, chip, (x, y, x + chip_size, y + chip_size), radius=chip_size * 0.28)
    draw = ImageDraw.Draw(img)
    _draw_bolt(draw, x + chip_size / 2, y + chip_size / 2, chip_size * 0.52, (255, 255, 255, 255))
    tx = x + chip_size + chip_size * 0.34
    tb = draw.textbbox((0, 0), text, font=text_font)
    ty = y + chip_size / 2 - (tb[3] - tb[1]) / 2 - tb[1]
    draw.text((tx, ty), text, font=text_font, fill=TEXT_PRIMARY)

def _footer_hairline(img: Image.Image, x0: float, x1: float, y: float,
                     alpha_peak: int = 128) -> None:
    """Draw the footer gradient hairline matching the site footer border."""
    width = max(int(x1 - x0), 2)
    data = bytearray()
    for i in range(width):
        t = i / (width - 1)
        r, g, b = _lerp(ACCENT, ACCENT_2, t)
        a = int(min(max(math.sin(math.pi * t), 0.0), 1.0) ** 1.2 * alpha_peak)
        data += bytes((r, g, b, a))
    strip = Image.frombytes("RGBA", (width, 1), bytes(data))
    img.alpha_composite(strip, (int(x0), int(y)))

def _domain_line(img: Image.Image, cx: float, cy: float, fnt) -> None:
    """Draw the site domain line with a small bolt glyph."""
    draw = ImageDraw.Draw(img)
    tb = draw.textbbox((0, 0), SITE_DOMAIN, font=fnt)
    th = tb[3] - tb[1]
    text_w = draw.textlength(SITE_DOMAIN, font=fnt)
    bolt_h = th * 0.92
    gap = bolt_h * 0.55
    total_w = text_w + gap + bolt_h * 0.72
    x = cx - total_w / 2
    _draw_bolt(draw, x + bolt_h * 0.36, cy, bolt_h, ACCENT_HOVER + (235,))
    x += bolt_h * 0.72 + gap
    ty = cy - th / 2 - tb[1]
    draw.text((x, ty), SITE_DOMAIN, font=fnt, fill=TEXT_MUTED)

def _hard_wrap_word(draw: ImageDraw.ImageDraw, word: str, fnt, max_width: float) -> List[str]:
    """Split a single word into chunks that fit the given width."""
    chunks = []
    current = ""
    for ch in word:
        if current and draw.textlength(current + ch, font=fnt) > max_width:
            chunks.append(current)
            current = ch
        else:
            current += ch
    if current:
        chunks.append(current)
    return chunks

def _wrap_balanced(draw: ImageDraw.ImageDraw, text: str, fnt, max_width: float,
                   max_lines: int) -> List[str]:
    """Wrap text into the fewest balanced lines minimizing squared slack widths."""
    words = []
    for word in text.split():
        if draw.textlength(word, font=fnt) > max_width:
            words.extend(_hard_wrap_word(draw, word, fnt, max_width))
        else:
            words.append(word)
    n = len(words)
    if n == 0:
        return [""]
    inf = float("inf")
    widths = [[inf] * n for _ in range(n)]
    for i in range(n):
        acc = ""
        for j in range(i, n):
            acc = (acc + " " + words[j]).strip()
            w = draw.textlength(acc, font=fnt)
            if w <= max_width:
                widths[i][j] = w
            else:
                break
    best = [inf] * (n + 1)
    best[0] = 0
    prev = [-1] * (n + 1)
    for j in range(1, n + 1):
        for i in range(j):
            if widths[i][j - 1] < inf and best[i] + 1 < best[j]:
                best[j] = best[i] + 1
                prev[j] = i
    min_lines = best[n]
    if min_lines > max_lines or min_lines == inf:
        return []
    cost = [[inf] * (n + 1) for _ in range(min_lines + 1)]
    back = [[-1] * (n + 1) for _ in range(min_lines + 1)]
    cost[0][0] = 0.0
    for line in range(1, min_lines + 1):
        for j in range(1, n + 1):
            for i in range(j):
                if widths[i][j - 1] < inf and cost[line - 1][i] < inf:
                    c = cost[line - 1][i] + (max_width - widths[i][j - 1]) ** 2
                    if c < cost[line][j]:
                        cost[line][j] = c
                        back[line][j] = i
    lines = []
    j = n
    for line in range(min_lines, 0, -1):
        i = back[line][j]
        lines.append(" ".join(words[i:j]))
        j = i
    lines.reverse()
    return lines

def _fit_title(draw: ImageDraw.ImageDraw, text: str, max_width: float, scale: float):
    """Pick the largest title size whose balanced wrap fits the allowed lines."""
    size = TITLE_BASE_SIZE * scale
    while size >= TITLE_MIN_SIZE * scale:
        fnt = get_font(FONT_TITLE, size)
        lines = _wrap_balanced(draw, text, fnt, max_width, TITLE_MAX_LINES)
        if lines:
            return lines, fnt
        size -= 4.0 * scale
    size = TITLE_MIN_SIZE * scale
    while size >= TITLE_FALLBACK_MIN_SIZE * scale:
        fnt = get_font(FONT_TITLE, size)
        lines = _wrap_balanced(draw, text, fnt, max_width, TITLE_FALLBACK_MAX_LINES)
        if lines:
            return lines, fnt
        size -= 2.0 * scale
    fnt = get_font(FONT_TITLE, TITLE_FALLBACK_MIN_SIZE * scale)
    lines = _wrap_balanced(draw, text, fnt, max_width, TITLE_FALLBACK_MAX_LINES)
    return (lines or [text]), fnt

def _draw_multiline(draw: ImageDraw.ImageDraw, lines: Sequence[str], fnt,
                    cx: float, cy: float) -> float:
    """Draw vertically centered lines and return the bottom y of the block."""
    line_h = fnt.size * TITLE_LINE_HEIGHT
    y = cy - line_h * len(lines) / 2
    ascent, descent = fnt.getmetrics()
    for line in lines:
        lw = draw.textlength(line, font=fnt)
        x = cx - lw / 2
        baseline_y = y + (line_h + ascent + descent) / 2 - descent
        draw.text((x, baseline_y - ascent), line, font=fnt, fill=TITLE_COLOR)
        y += line_h
    return y

def _fit_author_name(draw: ImageDraw.ImageDraw, name: str, fnt, max_width: float) -> str:
    """Truncate an author name with an ellipsis until it fits the given width."""
    if draw.textlength(name, font=fnt) <= max_width:
        return name
    while name and draw.textlength(name + "…", font=fnt) > max_width:
        name = name[:-1].rstrip()
    return name + "…"

def _draw_public_author(img: Image.Image, hairline_y: float, s: float,
                        author_name: str) -> None:
    """Draw the author signature: gradient disc with person glyph and the name."""
    draw = ImageDraw.Draw(img)
    name_f = get_font(FONT_BRAND, BYLINE_NAME_SIZE * s)
    name = _fit_author_name(draw, author_name, name_f, img.width * BYLINE_MAX_NAME_RATIO)
    nb = draw.textbbox((0, 0), name, font=name_f)
    name_w = draw.textlength(name, font=name_f)
    disc_d = BYLINE_DISC_SIZE * s
    gap = BYLINE_GAP * s
    glyph_h = PERSON_TARGET_HEIGHT * s
    size = glyph_h * PERSON_BOX / PERSON_VISUAL_HEIGHT
    group_w = disc_d + gap + name_w
    x0 = img.width - BYLINE_RIGHT_MARGIN * s - group_w
    disc_y = hairline_y - BYLINE_ABOVE_GAP * s - disc_d
    mid_y = disc_y + disc_d / 2
    text_top = mid_y - (nb[3] - nb[1]) / 2
    draw.text((x0 + disc_d + gap, text_top - nb[1]), name, font=name_f, fill=AUTHOR_NAME_COLOR + (255,))
    disc = int(round(disc_d))
    grad = _gradient_layer((disc, disc), ACCENT, ACCENT_2, 135.0)
    mask = Image.new("L", (disc, disc), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, disc - 1, disc - 1], fill=255)
    img.paste(grad, (int(x0), int(disc_y)), mask)
    _draw_person(
        draw,
        x0 + (disc_d - size * PERSON_VISUAL_WIDTH / PERSON_BOX) / 2,
        disc_y + (disc_d - glyph_h) / 2,
        size,
        (255, 255, 255, 255),
        max(int(round(size * PERSON_STROKE_RATIO)), 2),
    )

def render_cover(title: str, width: int = OG_WIDTH, height: int = OG_HEIGHT,
                 author_name: str | None = None) -> Image.Image:
    """Render the branded OG cover image for a post title and optional author."""
    s = height / 630.0
    img = Image.new("RGBA", (width, height), BG_PRIMARY + (255,))
    img.alpha_composite(_glow_layer((width, height), AURORA_GLOWS))
    draw = ImageDraw.Draw(img)
    _brand_row(img, 52 * s, 46 * s, 62 * s, SITE_NAME, get_font(FONT_BRAND, 33 * s))
    lines, fnt = _fit_title(draw, title, width * TITLE_MAX_WIDTH_RATIO, s)
    _draw_multiline(draw, lines, fnt, width / 2, height * 0.475)
    _draw_cat(img, s)
    hairline_y = height - 92 * s
    if author_name:
        _draw_public_author(img, hairline_y, s, author_name)
    _footer_hairline(img, width * 0.10, width * 0.90, hairline_y)
    _domain_line(img, width / 2, height - 52 * s, get_font(FONT_MONO, 21 * s))
    return img

def cover_png_bytes(title: str, width: int = OG_WIDTH, height: int = OG_HEIGHT,
                    author_name: str | None = None) -> bytes:
    """Render the OG cover and return it encoded as PNG bytes."""
    buffer = io.BytesIO()
    render_cover(title, width, height, author_name).save(buffer, format="PNG", optimize=True)
    return buffer.getvalue()
