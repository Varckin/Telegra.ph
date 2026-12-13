from functools import lru_cache
from pathlib import Path

from PIL import ImageFont


FONTS_DIR = Path(__file__).resolve().parent / "fonts"

@lru_cache(maxsize=64)
def get_font(name: str, size: int) -> ImageFont.FreeTypeFont:
    """Load a bundled TrueType font with caching by name and pixel size."""
    return ImageFont.truetype(str(FONTS_DIR / name), int(round(size)))
