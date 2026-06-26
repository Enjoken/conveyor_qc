import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
WEIGHTS_DIR = os.path.join(BASE_DIR, "weights")

DEFECT_WEIGHTS = os.path.join(WEIGHTS_DIR, "defect_detector.pt")
CODE_WEIGHTS = os.path.join(WEIGHTS_DIR, "code_detector.pt")

DEFAULT_RESOLUTION = (1280, 720)
DEFAULT_FPS = 30
DEFAULT_PROCESS_FPS = 2
TEST_VIDEO_PATH = os.path.join(os.path.expanduser("~"), "Downloads", "загруженное.mp4")
DEFAULT_CONF_DEFECT = 0.40
DEFAULT_CONF_CODE = 0.50
RESULT_COOLDOWN_SEC = 3.0

_DARK: dict = {
    "bg": "#1a1d23",
    "panel": "#1e2128",
    "border": "#2a2d35",
    "blue": "#2563eb",
    "text": "#e0e0e0",
    "text_secondary": "#9ca3af",
    "red": "#dc2626",
    "green": "#16a34a",
    "orange": "#d97706",
    "topbar": "#12151a",
    "navbg": "#0e1016",
    "input_bg": "#252830",
    "btn_secondary": "#2d3142",
    "btn_secondary_text": "#c5cae9",
    "handle": "#3a3d45",
}

_LIGHT: dict = {
    "bg": "#f0f2f5",
    "panel": "#ffffff",
    "border": "#d1d5db",
    "blue": "#2563eb",
    "text": "#111827",
    "text_secondary": "#6b7280",
    "red": "#dc2626",
    "green": "#16a34a",
    "orange": "#d97706",
    "topbar": "#ffffff",
    "navbg": "#f5f6f8",
    "input_bg": "#f0f2f5",
    "btn_secondary": "#e5e7eb",
    "btn_secondary_text": "#374151",
    "handle": "#9ca3af",
}

COLORS: dict = dict(_DARK)
_THEME: str = "dark"


def set_theme(name: str) -> None:
    global _THEME
    _THEME = name
    COLORS.update(_LIGHT if name == "light" else _DARK)


def current_theme() -> str:
    return _THEME


RESOLUTIONS = {
    "1280x720": (1280, 720),
    "1920x1080": (1920, 1080),
    "640x480": (640, 480),
}

CAMERAS = ["Камера 0", "Камера 1", "Тест видео"]
