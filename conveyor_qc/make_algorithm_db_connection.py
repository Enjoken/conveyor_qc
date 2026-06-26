from pathlib import Path
from PIL import Image, ImageDraw, ImageFont


OUT = Path("presentation_assets") / "algorithm_with_db_connection.png"
W, H = 1600, 900


def font(size, bold=False):
    candidates = [
        r"C:\Windows\Fonts\timesbd.ttf" if bold else r"C:\Windows\Fonts\times.ttf",
        r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


TITLE = font(48, True)
TEXT = font(17)
TEXT_BOLD = font(17, True)
SMALL = font(15)


def text_size(draw, text, fnt):
    box = draw.textbbox((0, 0), text, font=fnt)
    return box[2] - box[0], box[3] - box[1]


def draw_centered(draw, box, text, fnt=TEXT, fill="black", line_gap=4):
    x, y, w, h = box
    lines = text.split("\n")
    heights = [text_size(draw, line, fnt)[1] for line in lines]
    total_h = sum(heights) + line_gap * (len(lines) - 1)
    yy = y + (h - total_h) / 2
    for line, line_h in zip(lines, heights):
        line_w = text_size(draw, line, fnt)[0]
        draw.text((x + (w - line_w) / 2, yy), line, font=fnt, fill=fill)
        yy += line_h + line_gap


def terminator(draw, x, y, w, h, text):
    draw.rounded_rectangle((x, y, x + w, y + h), radius=h // 2, outline="black", width=2, fill="white")
    draw_centered(draw, (x, y, w, h), text)


def process(draw, x, y, w, h, text):
    draw.rectangle((x, y, x + w, y + h), outline="black", width=1, fill="white")
    draw_centered(draw, (x, y, w, h), text)


def predefined(draw, x, y, w, h, text):
    draw.rectangle((x, y, x + w, y + h), outline="black", width=1, fill="white")
    draw.line((x + 16, y, x + 16, y + h), fill="black", width=1)
    draw.line((x + w - 16, y, x + w - 16, y + h), fill="black", width=1)
    draw_centered(draw, (x, y, w, h), text)


def data_shape(draw, x, y, w, h, text):
    slant = 18
    draw.polygon(
        [(x + slant, y), (x + w, y), (x + w - slant, y + h), (x, y + h)],
        outline="black",
        fill="white",
    )
    draw.line((x + slant, y, x + w, y), fill="black", width=1)
    draw.line((x + w, y, x + w - slant, y + h), fill="black", width=1)
    draw.line((x + w - slant, y + h, x, y + h), fill="black", width=1)
    draw.line((x, y + h, x + slant, y), fill="black", width=1)
    draw_centered(draw, (x + 5, y, w - 10, h), text)


def decision(draw, cx, cy, w, h, text):
    points = [(cx, cy - h // 2), (cx + w // 2, cy), (cx, cy + h // 2), (cx - w // 2, cy)]
    draw.polygon(points, outline="black", fill="white")
    draw.line(points + [points[0]], fill="black", width=1)
    draw_centered(draw, (cx - w // 2 + 8, cy - h // 2, w - 16, h), text, SMALL)


def connector(draw, cx, cy, label):
    r = 24
    draw.ellipse((cx - r, cy - r, cx + r, cy + r), outline="black", width=1, fill="white")
    draw_centered(draw, (cx - r, cy - r, r * 2, r * 2), label, TEXT_BOLD)


def database(draw, x, y, w, h, text="База данных"):
    ellipse_h = max(24, h // 3)
    top_mid = y + ellipse_h // 2
    bottom_mid = y + h - ellipse_h // 2

    draw.rectangle((x, top_mid, x + w, bottom_mid), fill="white")
    draw.line((x, top_mid, x, bottom_mid), fill="black", width=2)
    draw.line((x + w, top_mid, x + w, bottom_mid), fill="black", width=2)
    draw.ellipse((x, y, x + w, y + ellipse_h), outline="black", width=2, fill="white")
    draw.arc((x, y + h - ellipse_h, x + w, y + h), start=0, end=180, fill="black", width=2)
    draw_centered(draw, (x + 4, y + 6, w - 8, h - 10), text, SMALL)


def arrow(draw, start, end, label=None, label_pos=0.5):
    import math

    x1, y1 = start
    x2, y2 = end
    draw.line((x1, y1, x2, y2), fill="black", width=1)
    angle = math.atan2(y2 - y1, x2 - x1)
    size = 9
    draw.polygon(
        [
            (x2, y2),
            (x2 - size * math.cos(angle - math.pi / 6), y2 - size * math.sin(angle - math.pi / 6)),
            (x2 - size * math.cos(angle + math.pi / 6), y2 - size * math.sin(angle + math.pi / 6)),
        ],
        fill="black",
    )
    if label:
        lx = x1 + (x2 - x1) * label_pos
        ly = y1 + (y2 - y1) * label_pos
        draw.text((lx + 6, ly - 18), label, font=SMALL, fill="black")


def polyline_arrow(draw, points, label=None):
    for p1, p2 in zip(points, points[1:-1]):
        draw.line((*p1, *p2), fill="black", width=1)
    arrow(draw, points[-2], points[-1], label=label)


img = Image.new("RGB", (W, H), "white")
d = ImageDraw.Draw(img)

title = "Блок-схема системы"
tw = text_size(d, title, TITLE)[0]
d.text(((W - tw) / 2, 16), title, font=TITLE, fill="black")

# Левая часть алгоритма.
terminator(d, 105, 130, 130, 46, "Начало")
process(d, 70, 205, 210, 58, "Подключение\nк БД")
database(d, 320, 205, 120, 58)
predefined(d, 70, 300, 210, 62, "Загрузка моделей\nнейросети")
data_shape(d, 62, 398, 226, 60, "Получение кадра\nс камеры")
predefined(d, 70, 495, 210, 62, "Распознавание\nштрихкода, QR\nи дефектов")
process(d, 360, 487, 205, 58, "Определение\nдефектов")
decision(d, 175, 620, 190, 86, "Штрихкод\nнайден?")
process(d, 360, 592, 205, 56, "Определение\nтовара")
database(d, 610, 585, 125, 72)
process(d, 55, 705, 210, 56, "Товар\nне определён")
connector(d, 455, 735, "А")

arrow(d, (170, 176), (170, 205))
arrow(d, (280, 234), (320, 234))
arrow(d, (320, 246), (280, 246))
arrow(d, (175, 263), (175, 300))
arrow(d, (175, 362), (175, 398))
arrow(d, (175, 458), (175, 495))
arrow(d, (175, 557), (175, 577))
arrow(d, (280, 526), (360, 516))
polyline_arrow(d, [(565, 516), (690, 516), (690, 486), (760, 486)])
arrow(d, (270, 620), (360, 620), "Да", 0.15)
arrow(d, (565, 620), (610, 620))
arrow(d, (610, 633), (565, 633))
polyline_arrow(d, [(175, 663), (175, 680), (160, 680), (160, 705)], "Нет")
polyline_arrow(d, [(160, 761), (160, 792), (455, 792), (455, 759)])
polyline_arrow(d, [(462, 620), (462, 676), (455, 676), (455, 711)])

# Правая часть алгоритма.
connector(d, 850, 105, "А")
decision(d, 850, 205, 190, 84, "QR содержит\nid и artcl?")
process(d, 635, 315, 220, 58, "План = 0\nпродавец не указан")
process(d, 930, 315, 240, 58, "Чтение продавца\nи артикула из QR")
process(d, 760, 455, 270, 62, "Сохранение\nрезультата")
database(d, 1090, 448, 125, 72)
data_shape(d, 765, 575, 260, 58, "Обновление журнала")
database(d, 1085, 568, 125, 72)
decision(d, 895, 705, 190, 84, "Продолжить\nработу?")
terminator(d, 828, 812, 135, 46, "Конец")
connector(d, 1325, 705, "Б")
connector(d, 455, 415, "Б")

arrow(d, (850, 129), (850, 163))
arrow(d, (755, 205), (745, 205), "Нет", 0.1)
polyline_arrow(d, [(745, 205), (745, 285), (745, 315)])
arrow(d, (945, 205), (1050, 205), "Да", 0.1)
polyline_arrow(d, [(1050, 205), (1050, 285), (1050, 315)])
polyline_arrow(d, [(745, 373), (745, 420), (895, 420), (895, 455)])
polyline_arrow(d, [(1050, 373), (1050, 420), (895, 420), (895, 455)])
arrow(d, (1030, 486), (1090, 486))
arrow(d, (1090, 500), (1030, 500))
arrow(d, (895, 517), (895, 575))
arrow(d, (1025, 604), (1085, 604))
arrow(d, (1085, 618), (1025, 618))
arrow(d, (895, 633), (895, 663))
arrow(d, (895, 747), (895, 812), "Нет", 0.15)
polyline_arrow(d, [(990, 705), (1325, 705)], "Да")
polyline_arrow(d, [(1325, 681), (1325, 115), (477, 115), (477, 391)])
arrow(d, (431, 415), (288, 428))

d.text((1510, 820), "5", font=font(34), fill="black")

OUT.parent.mkdir(parents=True, exist_ok=True)
img.save(OUT, quality=95)
print(f"Блок-схема сохранена: {OUT.resolve()}")
