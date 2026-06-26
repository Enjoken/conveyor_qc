import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

_DEFECT_COLOR_BGR  = (60, 60, 220)
_PACKAGE_COLOR_BGR = (200, 160, 50)
_CODE_COLOR_BGR    = (50, 200, 50)
_THICKNESS = 2
_PAD = 4
_FONT_SIZE = 14

_FONT_PATHS = [
    r"C:\Windows\Fonts\arial.ttf",
    r"C:\Windows\Fonts\calibri.ttf",
    r"C:\Windows\Fonts\tahoma.ttf",
    r"C:\Windows\Fonts\verdana.ttf",
]

def _load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for path in _FONT_PATHS:
        try:
            return ImageFont.truetype(path, size)
        except Exception:
            pass
    return ImageFont.load_default()


_FONT = _load_font(_FONT_SIZE)


def _bgr_to_rgb(color_bgr: tuple) -> tuple:
    return (color_bgr[2], color_bgr[1], color_bgr[0])


def _draw_label(frame_rgb: np.ndarray, x1: int, y1: int, text: str, color_bgr: tuple):
    pil = Image.fromarray(frame_rgb)
    draw = ImageDraw.Draw(pil)
    color_rgb = _bgr_to_rgb(color_bgr)

    bbox = draw.textbbox((0, 0), text, font=_FONT)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]

    lx1 = max(x1, 0)
    ly1 = max(y1 - th - _PAD * 2, 0)
    lx2 = lx1 + tw + _PAD * 2
    ly2 = ly1 + th + _PAD * 2

    draw.rectangle([lx1, ly1, lx2, ly2], fill=color_rgb)
    draw.text((lx1 + _PAD, ly1 + _PAD), text, font=_FONT, fill=(255, 255, 255))
    return np.array(pil)


def draw_detections(frame: np.ndarray, defects: list, packages: list, codes: list) -> np.ndarray:
    out = frame.copy()
    out_rgb = cv2.cvtColor(out, cv2.COLOR_BGR2RGB)

    if not defects:
        for p in packages:
            x1, y1, x2, y2 = [int(v) for v in p["bbox"]]
            cv2.rectangle(out, (x1, y1), (x2, y2), _PACKAGE_COLOR_BGR, _THICKNESS)
            label = "Package"
            out_rgb = cv2.cvtColor(out, cv2.COLOR_BGR2RGB)
            out_rgb = _draw_label(out_rgb, x1, y1, label, _PACKAGE_COLOR_BGR)
            out = cv2.cvtColor(out_rgb, cv2.COLOR_RGB2BGR)

    for d in defects:
        x1, y1, x2, y2 = [int(v) for v in d["bbox"]]
        cv2.rectangle(out, (x1, y1), (x2, y2), _DEFECT_COLOR_BGR, _THICKNESS)
        label = f"Defect: {d['class']}"
        out_rgb = cv2.cvtColor(out, cv2.COLOR_BGR2RGB)
        out_rgb = _draw_label(out_rgb, x1, y1, label, _DEFECT_COLOR_BGR)
        out = cv2.cvtColor(out_rgb, cv2.COLOR_RGB2BGR)

    for c in codes:
        x1, y1, x2, y2 = [int(v) for v in c["bbox"]]
        cv2.rectangle(out, (x1, y1), (x2, y2), _CODE_COLOR_BGR, _THICKNESS)
        label = "QR Code" if c["class"] == "qrcode" else "Barcode"
        out_rgb = cv2.cvtColor(out, cv2.COLOR_BGR2RGB)
        out_rgb = _draw_label(out_rgb, x1, y1, label, _CODE_COLOR_BGR)
        out = cv2.cvtColor(out_rgb, cv2.COLOR_RGB2BGR)

    return out


def crop_thumbnail(frame: np.ndarray, bbox: list, size=(60, 60)) -> np.ndarray:
    x1, y1, x2, y2 = [int(v) for v in bbox]
    h, w = frame.shape[:2]
    x1, y1 = max(0, x1), max(0, y1)
    x2, y2 = min(w, x2), min(h, y2)
    if x2 <= x1 or y2 <= y1:
        return np.zeros((size[1], size[0], 3), dtype=np.uint8)
    crop = frame[y1:y2, x1:x2]
    return cv2.resize(crop, size, interpolation=cv2.INTER_AREA)
