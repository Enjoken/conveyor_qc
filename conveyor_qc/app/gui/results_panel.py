import cv2
import numpy as np
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QFrame, QSizePolicy
)
from PyQt5.QtCore import Qt, pyqtSlot
from PyQt5.QtGui import QImage, QPixmap

from app.utils.config import COLORS
from app.utils.drawing import crop_thumbnail


def _np_to_pixmap_small(arr: np.ndarray) -> QPixmap:
    rgb = cv2.cvtColor(arr, cv2.COLOR_BGR2RGB)
    qimg = QImage(rgb.data, rgb.shape[1], rgb.shape[0],
                  rgb.strides[0], QImage.Format_RGB888)
    return QPixmap.fromImage(qimg)


class DetectionCard(QFrame):
    def __init__(self, title: str, line2: str, line3: str,
                 thumb: np.ndarray | None, accent: str, parent=None):
        super().__init__(parent)
        c = COLORS
        self.setStyleSheet(
            f"QFrame{{background:{c['input_bg']};border-radius:6px;"
            f"border:1px solid {c['border']};margin:1px;}}"
        )

        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 8, 0)
        outer.setSpacing(0)

        accent_bar = QWidget()
        accent_bar.setFixedWidth(3)
        accent_bar.setStyleSheet(
            f"background:{accent};border-top-left-radius:6px;"
            "border-bottom-left-radius:6px;margin:0;"
        )
        outer.addWidget(accent_bar)

        content = QHBoxLayout()
        content.setContentsMargins(10, 8, 0, 8)
        content.setSpacing(10)
        outer.addLayout(content)

        info = QVBoxLayout()
        info.setSpacing(3)

        name_lbl = QLabel(title)
        name_lbl.setStyleSheet(
            f"color:{c['text']};font-weight:600;font-size:13px;"
        )
        info.addWidget(name_lbl)

        if line2:
            l2 = QLabel(line2)
            l2.setWordWrap(True)
            l2.setStyleSheet(f"color:{c['text_secondary']};font-size:11px;")
            info.addWidget(l2)
        if line3:
            l3 = QLabel(line3)
            l3.setStyleSheet(f"color:{c['text_secondary']};font-size:11px;")
            info.addWidget(l3)

        content.addLayout(info, stretch=1)

        if thumb is not None:
            th_lbl = QLabel()
            px = _np_to_pixmap_small(thumb)
            th_lbl.setPixmap(px.scaled(60, 60, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            th_lbl.setFixedSize(62, 62)
            th_lbl.setStyleSheet(f"border:1px solid {c['border']};border-radius:4px;")
            content.addWidget(th_lbl)


class ScrollList(QScrollArea):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._container = QWidget()
        self._vlay = QVBoxLayout(self._container)
        self._vlay.setContentsMargins(2, 2, 2, 2)
        self._vlay.setSpacing(4)
        self._vlay.addStretch()
        self.setWidget(self._container)
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.apply_theme()

    def apply_theme(self):
        c = COLORS
        self.setStyleSheet(
            f"QScrollArea{{background:{c['panel']};border:none;}}"
            f"QScrollBar:vertical{{background:{c['bg']};width:6px;border-radius:3px;}}"
            f"QScrollBar::handle:vertical{{background:{c['handle']};border-radius:3px;min-height:20px;}}"
            "QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{height:0px;}"
        )
        self._container.setStyleSheet(f"background:{c['panel']};")
        self.viewport().setStyleSheet(f"background:{c['panel']};")

    def add_card(self, card: QWidget):
        self._vlay.insertWidget(self._vlay.count() - 1, card)

    def clear_cards(self):
        while self._vlay.count() > 1:
            item = self._vlay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()


class ResultsPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedWidth(295)
        self._defects = []
        self._codes = []
        self._show_defects = True
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 12, 10, 10)
        layout.setSpacing(8)

        self._sec_lbl = QLabel("Результаты")
        layout.addWidget(self._sec_lbl)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(6)
        self._btn_defects = QPushButton("Дефекты (0)")
        self._btn_codes = QPushButton("Коды (0)")
        for btn in (self._btn_defects, self._btn_codes):
            btn.setCheckable(True)
            btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self._btn_defects.setChecked(True)
        self._btn_defects.clicked.connect(lambda: self._switch(True))
        self._btn_codes.clicked.connect(lambda: self._switch(False))
        btn_row.addWidget(self._btn_defects)
        btn_row.addWidget(self._btn_codes)
        layout.addLayout(btn_row)

        self._scroll = ScrollList()
        layout.addWidget(self._scroll, stretch=1)

        self.apply_theme()

    def _switch(self, show_defects: bool):
        self._show_defects = show_defects
        self._btn_defects.setChecked(show_defects)
        self._btn_codes.setChecked(not show_defects)
        self._update_btn_styles()
        self._rebuild_list()

    def _update_btn_styles(self):
        c = COLORS
        active_def = (
            f"background:{c['red']};color:white;border-radius:6px;"
            "padding:6px 8px;font-weight:600;font-size:12px;"
        )
        active_cod = (
            f"background:{c['green']};color:white;border-radius:6px;"
            "padding:6px 8px;font-weight:600;font-size:12px;"
        )
        inactive = (
            f"background:{c['btn_secondary']};color:{c['btn_secondary_text']};"
            "border-radius:6px;padding:6px 8px;font-size:12px;"
        )
        self._btn_defects.setStyleSheet(active_def if self._show_defects else inactive)
        self._btn_codes.setStyleSheet(active_cod if not self._show_defects else inactive)

    def apply_theme(self):
        c = COLORS
        self._sec_lbl.setStyleSheet(
            f"color:{c['text_secondary']};font-size:11px;font-weight:600;padding-bottom:2px;"
        )
        self._update_btn_styles()
        self._scroll.apply_theme()
        self._rebuild_list()

    def _rebuild_list(self):
        self._scroll.clear_cards()
        if self._show_defects:
            for d in self._defects:
                card = DetectionCard("Дефект", "", "", d.get("_thumb"), COLORS["red"])
                self._scroll.add_card(card)
        else:
            for code in self._codes:
                type_name = "Штрих-код" if code.get("type") == "barcode" else "QR-код"
                line2 = code.get("content", "")
                card = DetectionCard(type_name, line2, "", code.get("_thumb"), COLORS["green"])
                self._scroll.add_card(card)

    @pyqtSlot(dict)
    def on_result(self, result: dict):
        frame = result.get("frame")
        self._defects = []
        for d in result.get("defects", []):
            entry = dict(d)
            if frame is not None and "bbox" in d:
                entry["_thumb"] = crop_thumbnail(frame, d["bbox"])
            self._defects.append(entry)

        self._codes = []
        for c in result.get("codes", []):
            entry = dict(c)
            if frame is not None and "bbox" in c:
                entry["_thumb"] = crop_thumbnail(frame, c["bbox"])
            self._codes.append(entry)

        nd, nc = len(self._defects), len(self._codes)
        self._btn_defects.setText(f"Дефекты ({nd})")
        self._btn_codes.setText(f"Коды ({nc})")
        self._rebuild_list()
