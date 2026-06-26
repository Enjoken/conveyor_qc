import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

fig, ax = plt.subplots(figsize=(9, 16))
ax.set_xlim(0, 9)
ax.set_ylim(0, 16)
ax.axis("off")
fig.patch.set_facecolor("white")

# ── helpers ────────────────────────────────────────────────────────────────

def rounded_rect(ax, x, y, w, h, text, fs=10):
    box = FancyBboxPatch((x - w/2, y - h/2), w, h,
                         boxstyle="round,pad=0.12", linewidth=1.2,
                         edgecolor="black", facecolor="white")
    ax.add_patch(box)
    ax.text(x, y, text, ha="center", va="center", fontsize=fs,
            fontfamily="DejaVu Sans", wrap=True,
            multialignment="center")

def parallelogram(ax, x, y, w, h, text, fs=10):
    dx = 0.25
    xs = [x-w/2+dx, x+w/2+dx, x+w/2-dx, x-w/2-dx]
    ys = [y-h/2,    y-h/2,    y+h/2,    y+h/2]
    ax.fill(xs, ys, "white", edgecolor="black", linewidth=1.2)
    ax.text(x, y, text, ha="center", va="center", fontsize=fs,
            fontfamily="DejaVu Sans", multialignment="center")

def diamond(ax, x, y, w, h, text, fs=10):
    xs = [x,      x+w/2, x,      x-w/2]
    ys = [y+h/2,  y,     y-h/2,  y]
    ax.fill(xs, ys, "white", edgecolor="black", linewidth=1.2)
    ax.text(x, y, text, ha="center", va="center", fontsize=fs,
            fontfamily="DejaVu Sans", multialignment="center")

def terminal(ax, x, y, w, h, text, fs=10):
    box = FancyBboxPatch((x - w/2, y - h/2), w, h,
                         boxstyle="round,pad=0.28", linewidth=1.2,
                         edgecolor="black", facecolor="white")
    ax.add_patch(box)
    ax.text(x, y, text, ha="center", va="center", fontsize=fs,
            fontfamily="DejaVu Sans")

def arrow(ax, x1, y1, x2, y2):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                arrowprops=dict(arrowstyle="-|>", color="black",
                                lw=1.2, mutation_scale=14))

def label(ax, x, y, text, fs=9):
    ax.text(x, y, text, ha="center", va="center", fontsize=fs,
            fontfamily="DejaVu Sans")

# ── layout (центр по X = 4.5) ──────────────────────────────────────────────
CX = 4.5
BW, BH = 3.2, 0.6   # ширина/высота прямоугольников
DW, DH = 3.4, 0.8   # ширина/высота ромбов
PW, PH = 3.2, 0.6   # параллелограмм

Y = {
    "start":    15.2,
    "stream":   14.0,
    "frame":    12.7,
    "detect?":  11.3,
    "area":     10.0,
    "extract":   8.8,
    "classify":  7.6,
    "defect?":   6.2,
    "journal":   5.0,
    "running?":  3.8,
    "end":       2.6,
}

# ── фигуры ─────────────────────────────────────────────────────────────────
terminal(ax, CX, Y["start"],    2.2, BH, "Начало")
parallelogram(ax, CX, Y["stream"],   PW, PH, "Видеопоток")
rounded_rect(ax, CX, Y["frame"],    BW, BH, "Выделение кадра\nиз видеопотока")
diamond(ax, CX, Y["detect?"],  DW, DH, "Обнаружен\nобъект?")
rounded_rect(ax, CX, Y["area"],     BW, BH, "Определение области\nдефекта")
rounded_rect(ax, CX, Y["extract"],  BW, BH, "Выделение найденной\nобласти дефекта")
rounded_rect(ax, CX, Y["classify"], BW, BH, "Классификация\nнейросетью")
diamond(ax, CX, Y["defect?"],  DW, DH, "Дефект\nподтверждён?")
parallelogram(ax, CX, Y["journal"],  PW, PH, "Вывод информации\nв журнал")
diamond(ax, CX, Y["running?"], DW, DH, "Приложение\nработает?")
terminal(ax, CX, Y["end"],      2.2, BH, "Конец")

# ── стрелки вниз (основная ветка) ─────────────────────────────────────────
arrow(ax, CX, Y["start"]   - BH/2, CX, Y["stream"]   + PH/2)
arrow(ax, CX, Y["stream"]  - PH/2, CX, Y["frame"]    + BH/2)
arrow(ax, CX, Y["frame"]   - BH/2, CX, Y["detect?"]  + DH/2)
arrow(ax, CX, Y["detect?"] - DH/2, CX, Y["area"]     + BH/2)
arrow(ax, CX, Y["area"]    - BH/2, CX, Y["extract"]  + BH/2)
arrow(ax, CX, Y["extract"] - BH/2, CX, Y["classify"] + BH/2)
arrow(ax, CX, Y["classify"]- BH/2, CX, Y["defect?"]  + DH/2)
arrow(ax, CX, Y["defect?"] - DH/2, CX, Y["journal"]  + PH/2)
arrow(ax, CX, Y["journal"] - PH/2, CX, Y["running?"] + DH/2)
arrow(ax, CX, Y["running?"]- DH/2, CX, Y["end"]      + BH/2)

# ── «нет» от detect? → влево → вниз → к следующему кадру ──────────────────
LX = 1.5   # левый столбец
arrow_y_detect_no = Y["detect?"]
# влево от ромба
ax.annotate("", xy=(LX, arrow_y_detect_no),
            xytext=(CX - DW/2, arrow_y_detect_no),
            arrowprops=dict(arrowstyle="-", color="black", lw=1.2))
label(ax, CX - DW/2 - 0.45, arrow_y_detect_no + 0.18, "нет")

# блок «Переход к следующему кадру»
NX, NY = LX, (Y["detect?"] + Y["frame"]) / 2
rounded_rect(ax, NX, NY, 2.2, 0.7, "Переход к\nследующему кадру", fs=9)

# от левой линии detect? вниз к блоку
ax.annotate("", xy=(LX, NY + 0.35), xytext=(LX, arrow_y_detect_no),
            arrowprops=dict(arrowstyle="-|>", color="black", lw=1.2, mutation_scale=14))

# от блока «переход» вверх к «Выделение кадра»
ax.annotate("", xy=(LX, Y["frame"] - BH/2),
            xytext=(LX, NY - 0.35),
            arrowprops=dict(arrowstyle="-", color="black", lw=1.2))
ax.annotate("", xy=(CX - BW/2, Y["frame"]),
            xytext=(LX, Y["frame"]),
            arrowprops=dict(arrowstyle="-|>", color="black", lw=1.2, mutation_scale=14))

# ── «нет» от defect? → влево → к тому же блоку «Переход» ─────────────────
defect_no_y = Y["defect?"]
ax.annotate("", xy=(LX, defect_no_y),
            xytext=(CX - DW/2, defect_no_y),
            arrowprops=dict(arrowstyle="-", color="black", lw=1.2))
label(ax, CX - DW/2 - 0.45, defect_no_y + 0.18, "нет")
ax.annotate("", xy=(LX, NY - 0.35),
            xytext=(LX, defect_no_y),
            arrowprops=dict(arrowstyle="-|>", color="black", lw=1.2, mutation_scale=14))

# ── «да» метки на основных ромбах ─────────────────────────────────────────
label(ax, CX + 0.5, Y["detect?"] - DH/2 - 0.18, "да")
label(ax, CX + 0.5, Y["defect?"] - DH/2 - 0.18, "да")

# ── «да»/«нет» для running? ───────────────────────────────────────────────
label(ax, CX - 0.5, Y["running?"] - DH/2 - 0.18, "нет")
label(ax, CX + DW/2 + 0.25, Y["running?"], "да")

# стрелка «да» от running? → вправо → вверх → к «Выделение кадра»
RX = 7.8
ax.annotate("", xy=(RX, Y["running?"]),
            xytext=(CX + DW/2, Y["running?"]),
            arrowprops=dict(arrowstyle="-", color="black", lw=1.2))
ax.annotate("", xy=(RX, Y["frame"]),
            xytext=(RX, Y["running?"]),
            arrowprops=dict(arrowstyle="-", color="black", lw=1.2))
ax.annotate("", xy=(CX + BW/2, Y["frame"]),
            xytext=(RX, Y["frame"]),
            arrowprops=dict(arrowstyle="-|>", color="black", lw=1.2, mutation_scale=14))

plt.tight_layout(pad=0.3)
plt.savefig("defect_flowchart.png", dpi=180, bbox_inches="tight",
            facecolor="white")
print("Сохранено: defect_flowchart.png")
