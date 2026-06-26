import time
import os
import numpy as np
import cv2
from PyQt5.QtCore import QThread, pyqtSignal
from app.utils.config import DEFAULT_RESOLUTION, DEFAULT_FPS, TEST_VIDEO_PATH


class VideoStream(QThread):
    frame_ready = pyqtSignal(np.ndarray)
    status_changed = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._camera_index = 0
        self._resolution = DEFAULT_RESOLUTION
        self._fps = DEFAULT_FPS
        self._running = False
        self._cap = None
        self._use_test = False
        self._custom_file_path = ""

    def set_camera(self, index: int):
        self._camera_index = index
        self._use_test = (index == 2)
        self._custom_file_path = ""

    def set_file_path(self, path: str):
        self._custom_file_path = path
        self._use_test = False

    def set_resolution(self, w: int, h: int):
        self._resolution = (w, h)

    def start_stream(self):
        self._running = True
        if not self.isRunning():
            self.start()

    def stop_stream(self):
        self._running = False
        self.wait(2000)

    def run(self):
        if self._custom_file_path:
            self._run_custom_file(self._custom_file_path)
            return
        if self._use_test:
            self._run_video_file()
            return

        self._cap = cv2.VideoCapture(self._camera_index)
        if not self._cap.isOpened():
            self.status_changed.emit("Отключено")
            self._run_test_pattern()
            return

        w, h = self._resolution
        self._cap.set(cv2.CAP_PROP_FRAME_WIDTH, w)
        self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, h)
        self._cap.set(cv2.CAP_PROP_FPS, self._fps)
        self.status_changed.emit("Подключено")

        delay = 1.0 / self._fps
        while self._running:
            ret, frame = self._cap.read()
            if not ret:
                break
            self.frame_ready.emit(frame)
            time.sleep(max(0, delay))

        self._cap.release()
        self._cap = None
        self.status_changed.emit("Отключено")

    def _run_custom_file(self, path: str):
        cap = cv2.VideoCapture(path)
        if not cap.isOpened():
            self.status_changed.emit("Ошибка открытия файла")
            self._run_test_pattern()
            return

        self.status_changed.emit(f"Файл: {os.path.basename(path)}")
        video_fps = cap.get(cv2.CAP_PROP_FPS)
        delay = 1.0 / video_fps if video_fps and video_fps > 0 else 1.0 / self._fps

        while self._running:
            ret, frame = cap.read()
            if not ret:
                cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                continue
            self.frame_ready.emit(frame)
            time.sleep(delay)

        cap.release()
        self.status_changed.emit("Отключено")

    def _run_video_file(self):
        if not os.path.isfile(TEST_VIDEO_PATH):
            self._run_test_pattern()
            return

        self._cap = cv2.VideoCapture(TEST_VIDEO_PATH)
        if not self._cap.isOpened():
            self._cap = None
            self._run_test_pattern()
            return

        self.status_changed.emit("Video file")
        video_fps = self._cap.get(cv2.CAP_PROP_FPS)
        delay = 1.0 / video_fps if video_fps and video_fps > 0 else 1.0 / self._fps
        w, h = self._resolution

        while self._running:
            ret, frame = self._cap.read()
            if not ret:
                self._cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                continue
            if frame.shape[1] != w or frame.shape[0] != h:
                frame = cv2.resize(frame, (w, h), interpolation=cv2.INTER_AREA)
            self.frame_ready.emit(frame)
            time.sleep(delay)

        self._cap.release()
        self._cap = None
        self.status_changed.emit("Disconnected")

    def _run_test_pattern(self):
        self.status_changed.emit("Подключено (тест)")
        w, h = self._resolution
        delay = 1.0 / self._fps
        t = 0
        while self._running:
            frame = self._make_test_frame(w, h, t)
            self.frame_ready.emit(frame)
            t += 1
            time.sleep(delay)

    @staticmethod
    def _make_test_frame(w: int, h: int, t: int) -> np.ndarray:
        frame = np.zeros((h, w, 3), dtype=np.uint8)
        # Conveyor belt gradient background
        for y in range(h):
            val = int(40 + 20 * (y / h))
            frame[y, :] = (val, val + 5, val + 10)
        # Moving box
        box_w, box_h = 300, 220
        speed = 3
        x_offset = int((t * speed) % (w + box_w)) - box_w
        y_offset = (h - box_h) // 2
        x1 = max(0, x_offset)
        y1 = y_offset
        x2 = min(w, x_offset + box_w)
        y2 = y1 + box_h
        if x2 > x1:
            cv2.rectangle(frame, (x1, y1), (x2, y2), (101, 82, 55), -1)
            cv2.rectangle(frame, (x1, y1), (x2, y2), (130, 110, 80), 2)
        # Conveyor lines
        line_y = h - 60
        cv2.line(frame, (0, line_y), (w, line_y), (60, 60, 60), 4)
        cv2.line(frame, (0, line_y + 30), (w, line_y + 30), (60, 60, 60), 4)
        return frame
