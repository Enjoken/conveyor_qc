from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QComboBox
)
from PyQt5.QtCore import Qt, pyqtSignal

from app.utils.config import CAMERAS, COLORS


class StatsPanel(QWidget):
    start_clicked = pyqtSignal()
    stop_clicked = pyqtSignal()
    camera_changed = pyqtSignal(int)
    open_file_clicked = pyqtSignal()

    def __init__(self, db_manager, defect_detector, code_detector, parent=None):
        super().__init__(parent)
        self._defect_det = defect_detector
        self._code_det = code_detector
        self.setFixedWidth(236)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 12, 10, 10)
        layout.setSpacing(3)

        self._sec_control = QLabel("Управление")
        layout.addWidget(self._sec_control)
        layout.addSpacing(4)

        self._btn_start = QPushButton("Запустить")
        self._btn_start.clicked.connect(self.start_clicked)
        layout.addWidget(self._btn_start)
        layout.addSpacing(3)

        self._btn_stop = QPushButton("Остановить")
        self._btn_stop.clicked.connect(self.stop_clicked)
        layout.addWidget(self._btn_stop)

        self._sec_source = QLabel("Источник видео")
        layout.addWidget(self._sec_source)
        layout.addSpacing(4)

        self._cam_combo = QComboBox()
        self._cam_combo.addItems(CAMERAS)
        self._cam_combo.currentIndexChanged.connect(self.camera_changed)
        layout.addWidget(self._cam_combo)
        layout.addSpacing(4)

        status_row = QHBoxLayout()
        status_row.setSpacing(5)
        self._status_dot = QLabel("●")
        self._status_lbl = QLabel("Подключено")
        status_row.addWidget(self._status_dot)
        status_row.addWidget(self._status_lbl)
        status_row.addStretch()
        layout.addLayout(status_row)
        layout.addSpacing(4)

        self._btn_open = QPushButton("Открыть файл...")
        self._btn_open.setCursor(Qt.PointingHandCursor)
        self._btn_open.clicked.connect(self.open_file_clicked)
        layout.addWidget(self._btn_open)

        self._sec_models = QLabel("Модели")
        layout.addWidget(self._sec_models)
        layout.addSpacing(4)

        self._defect_row = self._model_row("Дефекты упаковки", self._defect_det.is_loaded)
        self._code_row = self._model_row("QR и штрих-коды", self._code_det.is_loaded)
        layout.addLayout(self._defect_row["layout"])
        layout.addSpacing(2)
        layout.addLayout(self._code_row["layout"])

        layout.addStretch()

        self.apply_theme()

    def _model_row(self, name: str, loaded: bool) -> dict:
        row = QHBoxLayout()
        row.setSpacing(4)
        name_lbl = QLabel(name)
        status_lbl = QLabel("Активна" if loaded else "Заглушка")
        row.addWidget(name_lbl)
        row.addStretch()
        row.addWidget(status_lbl)
        return {"layout": row, "name": name_lbl, "status": status_lbl, "loaded": loaded}

    def apply_theme(self):
        c = COLORS
        sec_style = (
            f"color:{c['text_secondary']};font-size:11px;font-weight:600;"
            "padding-top:12px;padding-bottom:2px;"
        )
        for lbl in (self._sec_control, self._sec_source, self._sec_models):
            lbl.setStyleSheet(sec_style)

        self._btn_start.setStyleSheet(
            f"background:{c['blue']};color:white;border-radius:6px;"
            "padding:9px 12px;font-weight:600;font-size:13px;"
        )
        self._btn_stop.setStyleSheet(
            f"background:{c['btn_secondary']};color:{c['btn_secondary_text']};"
            "border-radius:6px;padding:8px 12px;font-size:13px;"
        )
        self._cam_combo.setStyleSheet(
            f"background:{c['input_bg']};color:{c['text']};"
            f"border:1px solid {c['border']};border-radius:5px;padding:5px 8px;"
        )
        self._status_lbl.setStyleSheet(f"color:{c['text_secondary']};font-size:12px;")
        self._btn_open.setStyleSheet(
            f"background:{c['input_bg']};color:{c['text']};"
            f"border:1px solid {c['border']};border-radius:6px;padding:7px 10px;font-size:12px;"
        )
        for info in (self._defect_row, self._code_row):
            info["name"].setStyleSheet(f"color:{c['text']};font-size:12px;")
            loaded = info["loaded"]
            color = c["green"] if loaded else c["orange"]
            info["status"].setStyleSheet(
                f"color:{color};font-size:12px;font-weight:600;"
            )

    def set_stream_status(self, status: str):
        connected = (
            "Подключено" in status
            or "Файл:" in status
            or "video" in status.lower()
            or "тест" in status.lower()
        )
        dot_color = COLORS["green"] if connected else COLORS["red"]
        self._status_dot.setStyleSheet(f"color:{dot_color};font-size:10px;")
        self._status_lbl.setText(status)

    def update_model_status(self):
        for info, det in (
            (self._defect_row, self._defect_det),
            (self._code_row, self._code_det),
        ):
            loaded = det.is_loaded
            info["loaded"] = loaded
            color = COLORS["green"] if loaded else COLORS["orange"]
            info["status"].setText("Активна" if loaded else "Заглушка")
            info["status"].setStyleSheet(
                f"color:{color};font-size:12px;font-weight:600;"
            )
