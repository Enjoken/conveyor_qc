import csv
import re
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView,
    QLineEdit, QComboBox, QDateEdit, QDialog, QTextEdit, QFileDialog,
    QFrame
)
from PyQt5.QtCore import Qt, QDate
from PyQt5.QtGui import QColor

from app.utils.config import COLORS


DEMO_DATE_FROM = QDate(2026, 5, 26)
DEMO_DATE_TO = QDate(2026, 6, 2)

def _qr_display(row_data: dict) -> str:
    raw = str(row_data.get("qrcode") or "").strip()
    article_match = re.search(
        r"(?:^|[?&;,\s|])(?:artcl|article_id|article|art|sku)\s*[:=]\s*([A-Za-zА-Яа-я0-9_-]+)",
        raw,
        re.IGNORECASE,
    )
    if article_match:
        return f"artcl: {article_match.group(1)}"
    return "—"


def _detail_html(details: dict) -> str:
    item = details.get("item", {})
    product = details.get("product", {})
    defects = details.get("defects", [])
    codes = details.get("codes", [])
    c = COLORS

    def row(label, value):
        return (
            f"<tr>"
            f"<td style='color:{c['text_secondary']};padding:4px 16px 4px 0;"
            f"white-space:nowrap;vertical-align:top'>{label}</td>"
            f"<td style='color:{c['text']};padding:4px 0'>{value}</td>"
            f"</tr>"
        )

    def section(title):
        return (
            f"<tr><td colspan='2' style='padding-top:16px;padding-bottom:6px;"
            f"border-top:1px solid {c['border']}'>"
            f"<span style='color:{c['text_secondary']};font-size:11px;font-weight:600'>"
            f"{title}</span></td></tr>"
        )

    nd = len(defects)
    nc = len(codes)
    rows = [
        f"<table width='100%' cellspacing='0' cellpadding='0' "
        f"style='font-size:13px;font-family:Segoe UI,Arial'>",
        section("Изделие"),
        row("ID", item.get("item_id", "")),
        row("Партия", item.get("batch", "")),
        row("Статус", item.get("status", "")),
        row("Время", item.get("timestamp", "")),
        row("Создано", str(item.get("created_at", ""))),
        section("Товар"),
        row("Наименование", item.get("product_name") or product.get("product_name") or "Не определено"),
        row("Тип", item.get("product_type") or product.get("product_type") or "—"),
        row("Продавец ID", item.get("seller_id") or "—"),
        row("План", f"{item.get('expected_quantity', 0)} шт."),
        row("Фактически", f"{item.get('actual_quantity', 0)} шт."),
        section(f"Дефекты ({nd})"),
    ]

    if defects:
        for d in defects:
            rows.append(row(
                d.get("class_name", ""),
                "Обнаружен"
            ))
    else:
        rows.append(row("", f"<span style='color:{c['green']}'>Не обнаружено</span>"))

    rows.append(section(f"Коды ({nc})"))
    if codes:
        for code in codes:
            rows.append(row(code.get("code_type", "тип"), code.get("content", "")))
    else:
        rows.append(row("", "—"))

    rows.append("</table>")
    return "".join(rows)


class ItemDetailDialog(QDialog):
    def __init__(self, details: dict, parent=None):
        super().__init__(parent)
        item_id = details.get("item", {}).get("item_id", "")
        self.setWindowTitle(f"Изделие {item_id}")
        self.setMinimumSize(500, 440)
        c = COLORS
        self.setStyleSheet(f"background:{c['bg']};color:{c['text']};")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 12)
        layout.setSpacing(12)

        text = QTextEdit()
        text.setReadOnly(True)
        text.setStyleSheet(
            f"background:{c['panel']};color:{c['text']};"
            f"border:1px solid {c['border']};border-radius:6px;"
        )
        text.setHtml(_detail_html(details))
        layout.addWidget(text)

        btn = QPushButton("Закрыть")
        btn.setFixedHeight(34)
        btn.setStyleSheet(
            f"background:{c['btn_secondary']};color:{c['btn_secondary_text']};"
            "border-radius:5px;padding:0 20px;font-size:13px;"
        )
        btn.clicked.connect(self.accept)
        layout.addWidget(btn, alignment=Qt.AlignRight)


class JournalTab(QWidget):
    COLUMNS = [
        "Время", "Товар", "Тип",
        "План", "Факт", "Продавец", "Партия",
        "Дефекты", "Штрих-код", "QR-код", "Статус"
    ]

    def __init__(self, db_manager, parent=None):
        super().__init__(parent)
        self._db = db_manager
        self._rows = []
        self._build_ui()
        self.refresh()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        self._filter_frame = QFrame()
        self._filter_frame.setObjectName("filterFrame")
        fl = QHBoxLayout(self._filter_frame)
        fl.setContentsMargins(8, 6, 8, 6)
        fl.setSpacing(8)

        self._lbl_from = QLabel("С:")
        self._date_from = QDateEdit(DEMO_DATE_FROM)
        self._date_from.setCalendarPopup(True)
        self._date_from.setDisplayFormat("yyyy-MM-dd")
        fl.addWidget(self._lbl_from)
        fl.addWidget(self._date_from)

        self._lbl_to = QLabel("По:")
        self._date_to = QDateEdit(DEMO_DATE_TO)
        self._date_to.setCalendarPopup(True)
        self._date_to.setDisplayFormat("yyyy-MM-dd")
        fl.addWidget(self._lbl_to)
        fl.addWidget(self._date_to)

        self._lbl_def = QLabel("Дефекты:")
        self._defect_combo = QComboBox()
        self._defect_combo.addItems(["Все", "С дефектами", "Без дефектов"])
        fl.addWidget(self._lbl_def)
        fl.addWidget(self._defect_combo)

        self._lbl_search = QLabel("Код:")
        self._search_edit = QLineEdit()
        self._search_edit.setPlaceholderText("Поиск по штрих-коду / QR...")
        fl.addWidget(self._lbl_search)
        fl.addWidget(self._search_edit)

        self._btn_filter = QPushButton("Применить")
        self._btn_filter.clicked.connect(self.refresh)
        fl.addWidget(self._btn_filter)

        self._btn_export = QPushButton("Экспорт CSV")
        self._btn_export.clicked.connect(self._export_csv)
        fl.addWidget(self._btn_export)

        layout.addWidget(self._filter_frame)

        self._table = QTableWidget(0, len(self.COLUMNS))
        self._table.setHorizontalHeaderLabels(self.COLUMNS)
        self._table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self._table.verticalHeader().hide()
        self._table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self._table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self._table.verticalHeader().setDefaultSectionSize(40)
        self._table.doubleClicked.connect(self._on_double_click)
        layout.addWidget(self._table)

        self.apply_theme()

    def _input_style(self) -> str:
        c = COLORS
        return (
            f"background:{c['input_bg']};color:{c['text']};"
            f"border:1px solid {c['border']};border-radius:5px;padding:5px 8px;font-size:12px;"
        )

    def apply_theme(self):
        c = COLORS
        self._filter_frame.setStyleSheet(
            f"#filterFrame{{background:{c['panel']};border-radius:6px;"
            f"border:1px solid {c['border']};}}"
        )
        inp = self._input_style()
        for w in (self._date_from, self._date_to, self._defect_combo, self._search_edit):
            w.setStyleSheet(inp)
        lbl_style = f"color:{c['text_secondary']};font-size:11px;"
        for lbl in (self._lbl_from, self._lbl_to, self._lbl_def, self._lbl_search):
            lbl.setStyleSheet(lbl_style)
        self._btn_filter.setStyleSheet(
            f"background:{c['blue']};color:white;border-radius:5px;"
            "padding:6px 14px;font-size:12px;font-weight:600;"
        )
        self._btn_export.setStyleSheet(
            f"background:{c['btn_secondary']};color:{c['btn_secondary_text']};"
            "border-radius:5px;padding:6px 14px;font-size:12px;"
        )
        self._table.setStyleSheet(
            f"QTableWidget{{background:{c['panel']};color:{c['text']};"
            f"gridline-color:{c['border']};border:none;font-size:12px;}}"
            f"QHeaderView::section{{background:{c['panel']};color:{c['text_secondary']};"
            f"border:none;border-bottom:1px solid {c['border']};"
            f"padding:8px 4px;font-size:10px;font-weight:600;}}"
            "QTableWidget::item{padding:6px 4px;}"
            f"QTableWidget::item:selected{{background:{c['blue']};}}"
        )
        self._fill_table()

    def refresh(self):
        df = self._date_from.date().toString("yyyy-MM-dd")
        dt = self._date_to.date().toString("yyyy-MM-dd")
        defect_filter = self._defect_combo.currentIndex()
        has_defect = None if defect_filter == 0 else (defect_filter == 1)
        search = self._search_edit.text().strip() or None
        rows = self._db.get_all_items(df, dt, has_defect, search)
        self._rows = [row for row in rows if row.get("barcode")]
        self._fill_table()

    def _fill_table(self):
        self._table.setRowCount(0)
        for row_data in self._rows:
            r = self._table.rowCount()
            self._table.insertRow(r)
            nd = row_data.get("defect_count", 0)

            self._set(r, 0, row_data.get("timestamp", ""))
            self._set(r, 1, row_data.get("product_name") or "Не определено")
            self._set(r, 2, row_data.get("product_type") or "—")
            self._set(r, 3, row_data.get("expected_quantity", 0))
            self._set(r, 4, row_data.get("actual_quantity", 0))
            self._set(r, 5, row_data.get("seller_id") or "—")
            self._set(r, 6, row_data.get("batch", ""))

            badge = QLabel(str(nd))
            badge.setAlignment(Qt.AlignCenter)
            color = COLORS["red"] if nd > 0 else COLORS["green"]
            badge.setStyleSheet(
                f"background:{color};color:white;border-radius:9px;"
                "font-weight:bold;font-size:11px;padding:2px 6px;"
            )
            container = QWidget()
            cl = QHBoxLayout(container)
            cl.setContentsMargins(2, 1, 2, 1)
            cl.addStretch()
            cl.addWidget(badge)
            cl.addStretch()
            self._table.setCellWidget(r, 7, container)

            self._set(r, 8, row_data.get("barcode") or "—")
            self._set(r, 9, _qr_display(row_data))
            self._set(r, 10, row_data.get("status", ""))

    def _set(self, row, col, text):
        item = QTableWidgetItem(str(text))
        item.setTextAlignment(Qt.AlignCenter)
        item.setForeground(QColor(COLORS["text"]))
        self._table.setItem(row, col, item)

    def _on_double_click(self, index):
        row = index.row()
        if row >= len(self._rows):
            return
        item_id = self._rows[row].get("item_id", "")
        details = self._db.get_item_details(item_id)
        if details:
            dlg = ItemDetailDialog(details, self)
            dlg.exec_()

    def _export_csv(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Сохранить CSV", "journal.csv", "CSV Files (*.csv)"
        )
        if not path:
            return
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f, delimiter=";")
            writer.writerow(self.COLUMNS)
            for row_data in self._rows:
                writer.writerow([
                    row_data.get("timestamp", ""),
                    row_data.get("product_name") or "Не определено",
                    row_data.get("product_type") or "—",
                    row_data.get("expected_quantity", 0),
                    row_data.get("actual_quantity", 0),
                    row_data.get("seller_id") or "",
                    row_data.get("batch", ""),
                    row_data.get("defect_count", 0),
                    row_data.get("barcode") or "",
                    _qr_display(row_data),
                    row_data.get("status", ""),
                ])
