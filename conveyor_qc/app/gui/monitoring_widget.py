import numpy as np
import cv2
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView, QSizePolicy
)
from PyQt5.QtCore import Qt, pyqtSlot
from PyQt5.QtGui import QImage, QPixmap, QColor

from app.utils.config import COLORS


def _np_to_pixmap(frame: np.ndarray, w: int, h: int) -> QPixmap:
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    qimg = QImage(rgb.data, rgb.shape[1], rgb.shape[0],
                  rgb.strides[0], QImage.Format_RGB888)
    return QPixmap.fromImage(qimg).scaled(w, h, Qt.KeepAspectRatio, Qt.SmoothTransformation)


class VideoLabel(QLabel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAlignment(Qt.AlignCenter)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self._has_frame = False
        self._show_placeholder()

    def _show_placeholder(self):
        self.setText("Нет сигнала — нажмите «Запустить»")
        self.setStyleSheet(
            f"background:#18191f;color:{COLORS['text_secondary']};"
            "font-size:13px;border-radius:6px;"
        )

    def update_frame(self, frame: np.ndarray):
        self._has_frame = True
        self.setText("")
        self.setStyleSheet("background:#18191f;border-radius:6px;")
        pw, ph = self.width(), self.height()
        if pw < 10 or ph < 10:
            pw, ph = 640, 480
        self.setPixmap(_np_to_pixmap(frame, pw, ph))

    def clear_frame(self):
        self._has_frame = False
        self.clear()
        self._show_placeholder()

    def apply_theme(self):
        if not self._has_frame:
            self._show_placeholder()


class RecentTable(QTableWidget):
    COLUMNS = ["Время", "Изображение", "Дефекты", "Штрих-код", "QR-код", "Статус"]

    def __init__(self, parent=None):
        super().__init__(0, len(self.COLUMNS), parent)
        self.setHorizontalHeaderLabels(self.COLUMNS)
        self.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.horizontalHeader().setSectionResizeMode(1, QHeaderView.Fixed)
        self.setColumnWidth(1, 70)
        self.verticalHeader().setDefaultSectionSize(56)
        self.verticalHeader().hide()
        self.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.setAlternatingRowColors(False)
        self.apply_theme()

    def apply_theme(self):
        c = COLORS
        self.setStyleSheet(
            f"QTableWidget{{background:{c['panel']};color:{c['text']};"
            f"gridline-color:{c['border']};border:none;font-size:12px;}}"
            f"QHeaderView::section{{background:{c['panel']};color:{c['text_secondary']};"
            f"border:none;border-bottom:1px solid {c['border']};"
            f"padding:7px 4px;font-size:11px;font-weight:600;}}"
            "QTableWidget::item{padding:5px;}"
            f"QTableWidget::item:selected{{background:{c['blue']};}}"
        )

    def add_result(self, result: dict, frame: np.ndarray | None = None):
        self.insertRow(0)
        self._set(0, 0, result.get("timestamp", ""))

        if frame is not None:
            thumb = cv2.resize(frame, (60, 44), interpolation=cv2.INTER_AREA)
            rgb = cv2.cvtColor(thumb, cv2.COLOR_BGR2RGB)
            qimg = QImage(rgb.data, rgb.shape[1], rgb.shape[0],
                          rgb.strides[0], QImage.Format_RGB888)
            lbl = QLabel()
            lbl.setPixmap(QPixmap.fromImage(qimg))
            lbl.setAlignment(Qt.AlignCenter)
            self.setCellWidget(0, 1, lbl)

        n_def = len(result.get("defects", []))
        badge = QLabel(str(n_def))
        badge.setAlignment(Qt.AlignCenter)
        color = COLORS["red"] if n_def > 0 else COLORS["green"]
        badge.setStyleSheet(
            f"background:{color};color:white;border-radius:9px;"
            "font-weight:bold;font-size:12px;padding:2px 6px;"
        )
        self.setCellWidget(0, 2, self._center_widget(badge))

        barcode = next(
            (c["content"] for c in result.get("codes", []) if c["type"] == "barcode"), "—"
        )
        qr = next(
            (c["content"] for c in result.get("codes", []) if c["type"] == "qrcode"), "—"
        )
        self._set(0, 3, barcode)
        self._set(0, 4, qr)
        self._set(0, 5, result.get("status", "Обработано"))

        while self.rowCount() > 10:
            self.removeRow(self.rowCount() - 1)

    def _set(self, row, col, text):
        item = QTableWidgetItem(str(text))
        item.setTextAlignment(Qt.AlignCenter)
        item.setForeground(QColor(COLORS["text"]))
        self.setItem(row, col, item)

    def _center_widget(self, w):
        container = QWidget()
        lay = QHBoxLayout(container)
        lay.setContentsMargins(2, 2, 2, 2)
        lay.addStretch()
        lay.addWidget(w)
        lay.addStretch()
        return container


class MonitoringWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        self._video_hdr = QLabel("Видеопоток")
        layout.addWidget(self._video_hdr)

        self._video = VideoLabel()
        self._video.setMinimumHeight(360)
        layout.addWidget(self._video, stretch=3)

        footer = QHBoxLayout()
        footer.setSpacing(10)
        self._fps_lbl = QLabel("FPS: —")
        self._sep_lbl = QLabel("|")
        self._ms_lbl = QLabel("— мс")
        footer.addWidget(self._fps_lbl)
        footer.addWidget(self._sep_lbl)
        footer.addWidget(self._ms_lbl)
        footer.addStretch()
        layout.addLayout(footer)

        self._history_hdr = QLabel("Последние проверки")
        layout.addWidget(self._history_hdr)

        self._table = RecentTable()
        layout.addWidget(self._table, stretch=2)

        self.apply_theme()

    def apply_theme(self):
        c = COLORS
        hdr_style = (
            f"color:{c['text_secondary']};font-size:11px;font-weight:600;"
            "padding:4px 0;"
        )
        self._video_hdr.setStyleSheet(hdr_style)
        self._history_hdr.setStyleSheet(hdr_style)
        foot_style = f"color:{c['text_secondary']};font-size:12px;"
        self._fps_lbl.setStyleSheet(foot_style)
        self._ms_lbl.setStyleSheet(foot_style)
        self._sep_lbl.setStyleSheet(f"color:{c['border']};font-size:12px;")
        self._video.apply_theme()
        self._table.apply_theme()

    @pyqtSlot(np.ndarray)
    def on_frame(self, frame: np.ndarray):
        self._video.update_frame(frame)

    @pyqtSlot(dict)
    def on_result(self, result: dict):
        fps = result.get("fps", 0)
        ms = result.get("response_ms", 0)
        self._fps_lbl.setText(f"FPS: {fps}")
        self._ms_lbl.setText(f"{ms} мс")
        self._table.add_result(result, result.get("frame"))

    def clear(self):
        self._video.clear_frame()
        self._fps_lbl.setText("FPS: —")
        self._ms_lbl.setText("— мс")
