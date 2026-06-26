import cv2
from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QStackedWidget, QPushButton, QFileDialog
)
from PyQt5.QtCore import Qt, pyqtSlot, pyqtSignal

from app.database.db_manager import DBManager
from app.models.defect_detector import DefectDetector
from app.models.code_detector import CodeDetector
from app.pipeline.video_stream import VideoStream
from app.pipeline.frame_processor import FrameProcessor
from app.gui.stats_panel import StatsPanel
from app.gui.monitoring_widget import MonitoringWidget
from app.gui.results_panel import ResultsPanel
from app.gui.journal_tab import JournalTab
from app.utils.config import COLORS, DEFECT_WEIGHTS, CODE_WEIGHTS


def _stylesheet() -> str:
    c = COLORS
    return f"""
QMainWindow {{
    background: {c['bg']};
}}
QWidget {{
    color: {c['text']};
    background: {c['bg']};
    font-family: 'Segoe UI', 'Inter', 'Helvetica Neue', Arial, sans-serif;
    font-size: 13px;
}}
QLabel {{
    background: transparent;
}}
QFrame {{
    background: {c['panel']};
}}
QScrollBar:vertical {{
    background: {c['bg']};
    width: 7px;
    border-radius: 3px;
    margin: 0;
}}
QScrollBar::handle:vertical {{
    background: {c['handle']};
    border-radius: 3px;
    min-height: 24px;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}
QScrollBar:horizontal {{
    background: {c['bg']};
    height: 7px;
    border-radius: 3px;
}}
QScrollBar::handle:horizontal {{
    background: {c['handle']};
    border-radius: 3px;
}}
QComboBox {{
    background: {c['input_bg']};
    color: {c['text']};
    border: 1px solid {c['border']};
    border-radius: 5px;
    font-size: 13px;
    padding: 5px 8px;
}}
QComboBox QAbstractItemView {{
    background: {c['panel']};
    color: {c['text']};
    selection-background-color: {c['blue']};
    border: 1px solid {c['border']};
    font-size: 13px;
    padding: 4px;
}}
QToolTip {{
    background: {c['panel']};
    color: {c['text']};
    border: 1px solid {c['border']};
    font-size: 12px;
    padding: 4px 8px;
}}
"""


class TopBar(QWidget):
    tab_changed = pyqtSignal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._build_ui()

    def _build_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self._nav_w = QWidget()
        self._nav_w.setFixedHeight(40)
        nr = QHBoxLayout(self._nav_w)
        nr.setContentsMargins(10, 0, 10, 0)
        nr.setSpacing(0)

        self._tab_btns: list[QPushButton] = []
        for i, name in enumerate(["Мониторинг", "Журнал"]):
            btn = TabButton(name)
            btn.clicked.connect(lambda _c, idx=i: self._on_tab(idx))
            nr.addWidget(btn)
            self._tab_btns.append(btn)
        nr.addStretch()
        self._tab_btns[0].setChecked(True)

        outer.addWidget(self._nav_w)

        self.apply_theme()

    def apply_theme(self):
        c = COLORS
        self.setStyleSheet(f"background:{c['navbg']};")
        self._nav_w.setStyleSheet(
            f"background:{c['navbg']};border-top:1px solid {c['border']};"
            f"border-bottom:1px solid {c['border']};"
        )
        for btn in self._tab_btns:
            btn._update_style()

    def _on_tab(self, idx: int):
        for i, btn in enumerate(self._tab_btns):
            btn.setChecked(i == idx)
        self.tab_changed.emit(idx)

    def switch_to(self, idx: int):
        self._on_tab(idx)


class TabButton(QPushButton):
    def __init__(self, text, parent=None):
        super().__init__(text, parent)
        self.setCheckable(True)
        self.setFixedHeight(36)
        self._update_style()

    def setChecked(self, val):
        super().setChecked(val)
        self._update_style()

    def _update_style(self):
        c = COLORS
        if self.isChecked():
            self.setStyleSheet(
                f"QPushButton{{background:transparent;color:{c['text']};"
                f"border:none;border-bottom:2px solid {c['blue']};"
                "padding:0 22px;font-size:13px;font-weight:600;}}"
            )
        else:
            self.setStyleSheet(
                f"QPushButton{{background:transparent;color:{c['text_secondary']};"
                "border:none;padding:0 22px;font-size:13px;}}"
                f"QPushButton:hover{{color:{c['text']};}}"
            )


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Контроль качества продукции")
        self.setMinimumSize(1200, 750)

        self._db = DBManager()
        self._defect_det = DefectDetector()
        self._code_det = CodeDetector()
        self._defect_det.load_weights(DEFECT_WEIGHTS)
        self._code_det.load_weights(CODE_WEIGHTS)

        self._stream = VideoStream()
        self._processor = FrameProcessor(self._defect_det, self._code_det)

        self._build_ui()
        self._connect_signals()

    def _build_ui(self):
        self.setStyleSheet(_stylesheet())
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self._top_bar = TopBar()
        self._top_bar.tab_changed.connect(self._on_tab_changed)
        root.addWidget(self._top_bar)

        self._stack = QStackedWidget()
        root.addWidget(self._stack)

        monitor_page = QWidget()
        ml = QHBoxLayout(monitor_page)
        ml.setContentsMargins(8, 8, 8, 8)
        ml.setSpacing(8)

        self._stats_panel = StatsPanel(self._db, self._defect_det, self._code_det)
        ml.addWidget(self._stats_panel)

        self._monitoring = MonitoringWidget()
        ml.addWidget(self._monitoring, stretch=1)

        self._results_panel = ResultsPanel()
        ml.addWidget(self._results_panel)

        self._stack.addWidget(monitor_page)

        self._journal = JournalTab(self._db)
        self._stack.addWidget(self._journal)

        self.statusBar().hide()

    def _connect_signals(self):
        self._stats_panel.start_clicked.connect(self._start)
        self._stats_panel.stop_clicked.connect(self._stop)
        self._stats_panel.camera_changed.connect(self._change_camera)
        self._stats_panel.open_file_clicked.connect(self._open_file)

        self._stream.frame_ready.connect(self._processor.push_frame)
        self._stream.status_changed.connect(self._stats_panel.set_stream_status)

        self._processor.processed_frame.connect(self._monitoring.on_frame)
        self._processor.detection_result.connect(self._monitoring.on_result)
        self._processor.detection_result.connect(self._results_panel.on_result)
        self._processor.detection_result.connect(self._save_result)

    @pyqtSlot()
    def _start(self):
        self._processor.start_processing()
        self._stream.start_stream()

    @pyqtSlot()
    def _stop(self):
        self._stream.stop_stream()
        self._processor.stop_processing()
        self._monitoring.clear()

    @pyqtSlot(int)
    def _change_camera(self, index: int):
        was_running = self._stream.isRunning()
        if was_running:
            self._stop()
        self._stream.set_camera(index)
        if was_running:
            self._start()

    @pyqtSlot(dict)
    def _save_result(self, result: dict):
        self._db.save_result(result)

    def _on_tab_changed(self, idx: int):
        self._stack.setCurrentIndex(idx)
        if idx == 1:
            self._journal.refresh()

    @pyqtSlot()
    def _open_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Открыть файл для проверки",
            "",
            "Медиафайлы (*.jpg *.jpeg *.png *.bmp *.tiff *.webp "
            "*.mp4 *.avi *.mov *.mkv *.webm);;"
            "Изображения (*.jpg *.jpeg *.png *.bmp *.tiff *.webp);;"
            "Видео (*.mp4 *.avi *.mov *.mkv *.webm);;"
            "Все файлы (*)",
        )
        if not path:
            return
        ext = path.rsplit(".", 1)[-1].lower() if "." in path else ""
        if ext in {"jpg", "jpeg", "png", "bmp", "tiff", "tif", "webp"}:
            self._open_image(path)
        else:
            self._open_video(path)

    def _open_image(self, path: str):
        import numpy as np
        data = np.fromfile(path, dtype=np.uint8)
        frame = cv2.imdecode(data, cv2.IMREAD_COLOR)
        if frame is None:
            return
        self._top_bar.switch_to(0)
        if self._stream.isRunning():
            self._stop()
        self._processor.process_once(frame)

    def _open_video(self, path: str):
        self._top_bar.switch_to(0)
        if self._stream.isRunning():
            self._stop()
        self._stream.set_file_path(path)
        self._start()

    def closeEvent(self, event):
        self._stop()
        event.accept()
