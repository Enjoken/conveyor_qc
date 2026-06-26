from pathlib import Path
from PIL import Image, ImageDraw, ImageFont


OUT = Path("presentation_assets") / "db_schema_for_slide.png"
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
HEADER = font(18, True)
BODY = font(15)
BODY_BOLD = font(15, True)
SMALL = font(13)


def text_width(draw, text, fnt):
    box = draw.textbbox((0, 0), text, font=fnt)
    return box[2] - box[0]


def grid(draw):
    for x in range(0, W, 16):
        draw.line((x, 64, x, H), fill="#E8EEF6", width=1)
    for y in range(64, H, 16):
        draw.line((0, y, W, y), fill="#E8EEF6", width=1)
    for x in range(0, W, 80):
        draw.line((x, 64, x, H), fill="#D9E2EF", width=1)
    for y in range(64, H, 80):
        draw.line((0, y, W, y), fill="#D9E2EF", width=1)


def table(draw, x, y, w, name, columns):
    row_h = 24
    header_h = 50
    h = header_h + row_h * len(columns) + 12

    draw.rectangle((x, y, x + w, y + h), fill="white", outline="#9CA3AF", width=1)
    draw.rectangle((x, y, x + w, y + 22), fill="#EEF2F7", outline="#D1D5DB", width=1)
    draw.rectangle((x, y + 22, x + w, y + header_h), fill="#F8FAFC", outline="#D1D5DB", width=1)
    draw.text((x + 10, y + 4), "public", font=SMALL, fill="#374151")
    draw.text((x + 10, y + 27), name, font=HEADER, fill="#111827")

    yy = y + header_h + 8
    anchors = {}
    for marker, col, desc in columns:
        marker_color = "#D97706" if marker == "PK" else "#6B7280" if marker == "FK" else "#10B981"
        marker_text = marker or "▯"
        draw.text((x + 10, yy), marker_text, font=BODY_BOLD if marker else BODY, fill=marker_color)
        draw.text((x + 52, yy), col, font=BODY, fill="#111827")
        draw.text((x + 190, yy + 1), desc, font=SMALL, fill="#64748B")
        anchors[col] = (x, y, w, yy + 9)
        yy += row_h
    return {"x": x, "y": y, "w": w, "h": h, "anchors": anchors}


def line(draw, points):
    for p1, p2 in zip(points, points[1:]):
        draw.line((*p1, *p2), fill="#374151", width=1)


def crow_foot(draw, x, y, direction="right"):
    size = 12
    if direction == "right":
        draw.line((x, y, x - size, y - size), fill="#374151", width=1)
        draw.line((x, y, x - size, y + size), fill="#374151", width=1)
        draw.line((x - size, y - size, x - size, y + size), fill="#374151", width=1)
    elif direction == "left":
        draw.line((x, y, x + size, y - size), fill="#374151", width=1)
        draw.line((x, y, x + size, y + size), fill="#374151", width=1)
        draw.line((x + size, y - size, x + size, y + size), fill="#374151", width=1)


def one_mark(draw, x, y):
    draw.line((x, y - 13, x, y + 13), fill="#374151", width=2)


def relation(draw, left, right, y_left, y_right, bend_x=None):
    x1 = left["x"] + left["w"] + 4
    x2 = right["x"] - 4
    if bend_x is None:
        bend_x = (x1 + x2) // 2
    line(draw, [(x1, y_left), (bend_x, y_left), (bend_x, y_right), (x2, y_right)])
    one_mark(draw, x1, y_left)
    crow_foot(draw, x2, y_right, "right")


img = Image.new("RGB", (W, H), "white")
d = ImageDraw.Draw(img)
grid(d)

title = "UML-диаграмма"
d.text(((W - text_width(d, title, TITLE)) / 2, 8), title, font=TITLE, fill="black")

products = table(
    d,
    150,
    125,
    335,
    "products",
    [
        ("PK", "id", "идентификатор"),
        ("", "product_name", "название товара"),
        ("", "product_type", "тип товара"),
        ("", "barcode", "штрихкод"),
        ("", "unit", "ед. изм."),
    ],
)

items = table(
    d,
    630,
    95,
    390,
    "items",
    [
        ("PK", "id", "идентификатор"),
        ("", "item_id", "BOX-YYYY-MM-DD"),
        ("FK", "product_id", "products.id"),
        ("", "product_name", "из barcode"),
        ("", "product_type", "тип товара"),
        ("", "seller_id", "id из QR"),
        ("", "expected_quantity", "план"),
        ("", "actual_quantity", "факт"),
        ("", "batch", "партия"),
        ("", "has_defect", "наличие дефекта"),
        ("", "status", "статус"),
        ("", "created_at", "дата записи"),
    ],
)

codes = table(
    d,
    150,
    510,
    335,
    "codes",
    [
        ("PK", "id", "идентификатор"),
        ("FK", "item_id", "items.item_id"),
        ("", "code_type", "barcode / qrcode"),
        ("", "content", "значение кода"),
    ],
)

defects = table(
    d,
    1110,
    510,
    335,
    "defects",
    [
        ("PK", "id", "идентификатор"),
        ("FK", "item_id", "items.item_id"),
        ("", "class_name", "класс дефекта"),
    ],
)

relation(
    d,
    products,
    items,
    products["anchors"]["id"][3],
    items["anchors"]["product_id"][3],
)
relation(
    d,
    items,
    defects,
    items["anchors"]["item_id"][3],
    defects["anchors"]["item_id"][3],
    bend_x=1065,
)

# items -> codes: линия идёт влево, поэтому рисуем отдельно.
x1 = items["x"] - 4
y1 = items["anchors"]["item_id"][3] + 18
x2 = codes["x"] + codes["w"] + 4
y2 = codes["anchors"]["item_id"][3]
line(d, [(x1, y1), (555, y1), (555, y2), (x2, y2)])
one_mark(d, x1, y1)
crow_foot(d, x2, y2, "left")

d.rectangle((160, 800, 1445, 844), fill="white", outline="#9CA3AF", width=1)
d.text(
    (180, 812),
    "Логика: штрихкод определяет товар; QR вида id=101;artcl=000101 хранит продавца и артикул.",
    font=BODY,
    fill="#111827",
)

d.text((1510, 820), "6", font=font(34), fill="black")

OUT.parent.mkdir(parents=True, exist_ok=True)
img.save(OUT, quality=95)
print(f"UML-диаграмма сохранена: {OUT.resolve()}")
