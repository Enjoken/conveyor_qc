import time
import uuid
from datetime import datetime
import numpy as np
from PyQt5.QtCore import QThread, pyqtSignal

from app.models.defect_detector import DefectDetector
from app.models.code_detector import CodeDetector
from app.utils.drawing import draw_detections, crop_thumbnail
from app.utils.config import DEFAULT_CONF_DEFECT, DEFAULT_CONF_CODE, DEFAULT_PROCESS_FPS, RESULT_COOLDOWN_SEC


def _make_item_id() -> str:
    today = datetime.now().strftime("%Y-%m-%d")
    suffix = str(uuid.uuid4().int)[:6]
    return f"BOX-{today}-{suffix}"


class FrameProcessor(QThread):
    processed_frame = pyqtSignal(np.ndarray)
    detection_result = pyqtSignal(dict)

    def __init__(self, defect_detector: DefectDetector, code_detector: CodeDetector, parent=None):
        super().__init__(parent)
        self._defect_det = defect_detector
        self._code_det = code_detector
        self._queue = []
        self._running = False
        self._lock = __import__("threading").Lock()
        self._fps_counter = []
        self._min_process_interval = 1.0 / max(1, DEFAULT_PROCESS_FPS)
        self._last_processed_at = 0.0
        self._last_result_at = 0.0

    def push_frame(self, frame: np.ndarray):
        with self._lock:
            self._queue = [frame]  # keep only latest

    def start_processing(self):
        self._running = True
        self._last_processed_at = 0.0
        if not self.isRunning():
            self.start()

    def stop_processing(self):
        self._running = False
        self.wait(2000)

    def process_once(self, frame: np.ndarray):
        t0 = time.perf_counter()
        all_detections = self._defect_det.detect(frame, DEFAULT_CONF_DEFECT)
        codes = self._code_det.detect(frame, DEFAULT_CONF_CODE)
        elapsed_ms = int((time.perf_counter() - t0) * 1000)

        defects = [d for d in all_detections if d.get("is_defect", True)]
        packages = [d for d in all_detections if not d.get("is_defect", True)]

        code_entries = []
        for c in codes:
            code_entries.append({
                "type": c["class"],
                "content": c.get("content", ""),
                "confidence": c.get("confidence", 0.0),
                "bbox": c.get("bbox", []),
            })

        today = datetime.now().strftime("%Y-%m-%d")
        result = {
            "timestamp": datetime.now().strftime("%H:%M:%S"),
            "item_id": _make_item_id(),
            "batch": f"PA-{today}",
            "defects": defects,
            "codes": code_entries,
            "has_defect": len(defects) > 0,
            "status": "Обработано",
            "fps": 0,
            "response_ms": elapsed_ms,
            "frame": frame,
        }

        annotated = draw_detections(frame, defects, packages, codes)
        self.processed_frame.emit(annotated)
        self.detection_result.emit(result)

    def run(self):
        while self._running:
            frame = None
            with self._lock:
                if self._queue:
                    frame = self._queue.pop(0)
            if frame is None:
                time.sleep(0.005)
                continue

            now = time.perf_counter()
            wait_s = self._min_process_interval - (now - self._last_processed_at)
            if wait_s > 0:
                time.sleep(wait_s)
            self._last_processed_at = time.perf_counter()

            t0 = time.perf_counter()
            all_detections = self._defect_det.detect(frame, DEFAULT_CONF_DEFECT)
            codes = self._code_det.detect(frame, DEFAULT_CONF_CODE)
            elapsed_ms = int((time.perf_counter() - t0) * 1000)

            now = time.time()
            self._fps_counter = [ts for ts in self._fps_counter if now - ts < 1.0]
            self._fps_counter.append(now)
            fps = round(len(self._fps_counter), 1)

            defects = [d for d in all_detections if d.get("is_defect", True)]
            packages = [d for d in all_detections if not d.get("is_defect", True)]

            annotated = draw_detections(frame, defects, packages, codes)

            code_entries = []
            for c in codes:
                code_entries.append({
                    "type": c["class"],
                    "content": c.get("content", ""),
                    "confidence": c.get("confidence", 0.0),
                    "bbox": c.get("bbox", []),
                })

            today = datetime.now().strftime("%Y-%m-%d")
            result = {
                "timestamp": datetime.now().strftime("%H:%M:%S"),
                "item_id": _make_item_id(),
                "batch": f"PA-{today}",
                "defects": defects,
                "codes": code_entries,
                "has_defect": len(defects) > 0,
                "status": "Обработано",
                "fps": fps,
                "response_ms": elapsed_ms,
                "frame": frame,
            }

            self.processed_frame.emit(annotated)
            now_ts = time.time()
            if (defects or code_entries) and (now_ts - self._last_result_at >= RESULT_COOLDOWN_SEC):
                self._last_result_at = now_ts
                self.detection_result.emit(result)
