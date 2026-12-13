from os import getenv


OG_WIDTH = 1200
OG_HEIGHT = 630

OG_CACHE_CONTROL = "public, max-age=86400"

SITE_NAME = "QuickNote"
SITE_DOMAIN = getenv('ALLOWED_HOSTS')

BG_PRIMARY = (11, 13, 18)
TEXT_PRIMARY = (232, 235, 242)
TITLE_COLOR = (244, 246, 251)
TEXT_MUTED = (100, 109, 128)
ACCENT = (108, 140, 255)
ACCENT_HOVER = (142, 162, 255)
ACCENT_2 = (168, 85, 247)

FONT_TITLE = "InterDisplay-ExtraBold.ttf"
FONT_BRAND = "Inter-Bold.ttf"
FONT_MONO = "JetBrainsMono-Regular.ttf"

TITLE_BASE_SIZE = 74.0
TITLE_MIN_SIZE = 50.0
TITLE_FALLBACK_MIN_SIZE = 22.0
TITLE_MAX_LINES = 3
TITLE_FALLBACK_MAX_LINES = 6
TITLE_MAX_WIDTH_RATIO = 0.84
TITLE_LINE_HEIGHT = 1.16

BOLT_POINTS = [
    (13.5, 2.0),
    (4.8, 13.4),
    (10.4, 13.4),
    (9.9, 22.0),
    (19.2, 10.0),
    (13.0, 10.0),
]
BOLT_BOX = (4.8, 2.0, 19.2, 22.0)

AURORA_GLOWS = [
    {"cx": 0.12, "cy": -0.06, "rx": 0.52, "ry": 0.72, "rgb": ACCENT, "a": 0.184},
    {"cx": 0.88, "cy": -0.10, "rx": 0.55, "ry": 0.80, "rgb": ACCENT_2, "a": 0.1495},
    {"cx": 0.50, "cy": 1.12, "rx": 0.75, "ry": 0.66, "rgb": ACCENT, "a": 0.0805},
]
