from __future__ import annotations

import os
import random
from dataclasses import dataclass
from typing import Any, Sequence

import cv2
import numpy as np

try:
    import torch
    import torch.nn as nn
    import torch.nn.functional as F

    TORCH_AVAILABLE = True
except ImportError:
    TORCH_AVAILABLE = False

try:
    from pyzbar.pyzbar import decode as pyzbar_decode

    PYZBAR_AVAILABLE = True
except Exception:
    pyzbar_decode = None
    PYZBAR_AVAILABLE = False


@dataclass
class DetectorConfig:
    num_classes: int = 2
    input_size: int = 512
    stride: int = 16
    score_threshold: float = 0.35
    nms_iou_threshold: float = 0.45
    max_detections: int = 100


if TORCH_AVAILABLE:

    class ConvBNAct(nn.Module):
        def __init__(self, in_channels: int, out_channels: int, stride: int = 1) -> None:
            super().__init__()
            self.block = nn.Sequential(
                nn.Conv2d(in_channels, out_channels, kernel_size=3, stride=stride, padding=1, bias=False),
                nn.BatchNorm2d(out_channels),
                nn.SiLU(inplace=True),
            )

        def forward(self, x: torch.Tensor) -> torch.Tensor:
            return self.block(x)


    class ResidualBlock(nn.Module):
        def __init__(self, channels: int) -> None:
            super().__init__()
            self.conv1 = ConvBNAct(channels, channels)
            self.conv2 = nn.Sequential(
                nn.Conv2d(channels, channels, kernel_size=3, padding=1, bias=False),
                nn.BatchNorm2d(channels),
            )
            self.act = nn.SiLU(inplace=True)

        def forward(self, x: torch.Tensor) -> torch.Tensor:
            return self.act(x + self.conv2(self.conv1(x)))


    class TinyCodeDetector(nn.Module):
        def __init__(self, num_classes: int) -> None:
            super().__init__()
            self.stem = nn.Sequential(
                ConvBNAct(3, 32, stride=2),
                ConvBNAct(32, 64, stride=2),
                ResidualBlock(64),
                ConvBNAct(64, 128, stride=2),
                ResidualBlock(128),
                ConvBNAct(128, 192, stride=2),
                ResidualBlock(192),
                ResidualBlock(192),
            )
            self.neck = nn.Sequential(
                ConvBNAct(192, 192),
                ConvBNAct(192, 192),
            )
            self.cls_head = nn.Sequential(
                ConvBNAct(192, 128),
                nn.Conv2d(128, num_classes, kernel_size=1),
            )
            self.obj_head = nn.Sequential(
                ConvBNAct(192, 128),
                nn.Conv2d(128, 1, kernel_size=1),
            )
            self.box_head = nn.Sequential(
                ConvBNAct(192, 128),
                nn.Conv2d(128, 4, kernel_size=1),
            )

        def forward(self, x: torch.Tensor) -> dict[str, torch.Tensor]:
            features = self.neck(self.stem(x))
            return {
                "cls": self.cls_head(features),
                "obj": self.obj_head(features),
                "box": F.softplus(self.box_head(features)),
            }


    def box_iou(boxes1: torch.Tensor, boxes2: torch.Tensor) -> torch.Tensor:
        if boxes1.numel() == 0 or boxes2.numel() == 0:
            return torch.zeros((boxes1.shape[0], boxes2.shape[0]), device=boxes1.device)
        top_left = torch.maximum(boxes1[:, None, :2], boxes2[:, :2])
        bottom_right = torch.minimum(boxes1[:, None, 2:], boxes2[:, 2:])
        wh = (bottom_right - top_left).clamp(min=0)
        intersection = wh[..., 0] * wh[..., 1]
        area1 = ((boxes1[:, 2] - boxes1[:, 0]).clamp(min=0) * (boxes1[:, 3] - boxes1[:, 1]).clamp(min=0))[:, None]
        area2 = ((boxes2[:, 2] - boxes2[:, 0]).clamp(min=0) * (boxes2[:, 3] - boxes2[:, 1]).clamp(min=0))[None, :]
        union = area1 + area2 - intersection + 1e-6
        return intersection / union


    def nms(boxes: torch.Tensor, scores: torch.Tensor, iou_threshold: float) -> torch.Tensor:
        if boxes.numel() == 0:
            return torch.empty((0,), dtype=torch.long, device=boxes.device)
        order = scores.argsort(descending=True)
        keep: list[int] = []
        while order.numel() > 0:
            current = int(order[0])
            keep.append(current)
            if order.numel() == 1:
                break
            rest = order[1:]
            ious = box_iou(boxes[current].unsqueeze(0), boxes[rest]).squeeze(0)
            order = rest[ious <= iou_threshold]
        return torch.tensor(keep, dtype=torch.long, device=boxes.device)


    def decode_predictions(
        outputs: dict[str, torch.Tensor],
        config: DetectorConfig,
        image_sizes: Sequence[tuple[int, int]],
        score_threshold: float | None = None,
    ) -> list[dict[str, torch.Tensor]]:
        threshold = config.score_threshold if score_threshold is None else float(score_threshold)
        cls_scores = outputs["cls"].sigmoid()
        obj_scores = outputs["obj"].sigmoid()
        box_offsets = outputs["box"]
        batch_size, _, feature_h, feature_w = cls_scores.shape
        device = cls_scores.device

        y_coords, x_coords = torch.meshgrid(
            torch.arange(feature_h, device=device),
            torch.arange(feature_w, device=device),
            indexing="ij",
        )
        center_x = (x_coords + 0.5) * config.stride
        center_y = (y_coords + 0.5) * config.stride

        predictions: list[dict[str, torch.Tensor]] = []
        for batch_index in range(batch_size):
            class_scores, class_labels = cls_scores[batch_index].max(dim=0)
            confidence = class_scores * obj_scores[batch_index, 0]
            keep_mask = confidence > threshold

            if keep_mask.sum() == 0:
                predictions.append(
                    {
                        "boxes": torch.empty((0, 4), device=device),
                        "scores": torch.empty((0,), device=device),
                        "labels": torch.empty((0,), dtype=torch.long, device=device),
                    }
                )
                continue

            offsets = box_offsets[batch_index].permute(1, 2, 0)[keep_mask]
            kept_center_x = center_x[keep_mask]
            kept_center_y = center_y[keep_mask]
            boxes = torch.stack(
                [
                    kept_center_x - offsets[:, 0] * config.stride,
                    kept_center_y - offsets[:, 1] * config.stride,
                    kept_center_x + offsets[:, 2] * config.stride,
                    kept_center_y + offsets[:, 3] * config.stride,
                ],
                dim=1,
            )
            image_h, image_w = image_sizes[batch_index]
            boxes[:, 0::2] = boxes[:, 0::2].clamp(0, image_w - 1)
            boxes[:, 1::2] = boxes[:, 1::2].clamp(0, image_h - 1)
            scores = confidence[keep_mask]
            labels = class_labels[keep_mask]

            final_boxes: list[torch.Tensor] = []
            final_scores: list[torch.Tensor] = []
            final_labels: list[torch.Tensor] = []
            for class_index in labels.unique():
                class_mask = labels == class_index
                class_boxes = boxes[class_mask]
                class_scores_for_label = scores[class_mask]
                keep_indices = nms(class_boxes, class_scores_for_label, config.nms_iou_threshold)
                final_boxes.append(class_boxes[keep_indices])
                final_scores.append(class_scores_for_label[keep_indices])
                final_labels.append(torch.full_like(class_scores_for_label[keep_indices], int(class_index), dtype=torch.long))

            boxes = torch.cat(final_boxes, dim=0) if final_boxes else torch.empty((0, 4), device=device)
            scores = torch.cat(final_scores, dim=0) if final_scores else torch.empty((0,), device=device)
            labels = torch.cat(final_labels, dim=0) if final_labels else torch.empty((0,), dtype=torch.long, device=device)
            if scores.numel() > config.max_detections:
                order = scores.argsort(descending=True)[: config.max_detections]
                boxes = boxes[order]
                scores = scores[order]
                labels = labels[order]
            predictions.append({"boxes": boxes, "scores": scores, "labels": labels})
        return predictions


class CodeDetector:
    _STUB_CLASSES = ["barcode", "qrcode"]
    _STUB_BARCODE = "2048171727362"
    _STUB_QR = "id=101;artcl=000101"

    def __init__(self):
        self._loaded = False
        self.class_names = self._STUB_CLASSES[:]
        self._model = None
        self._config: DetectorConfig | None = None
        self._device = "cuda" if TORCH_AVAILABLE and torch.cuda.is_available() else "cpu"
        self._last_error = ""

    def load_weights(self, path: str) -> bool:
        if not TORCH_AVAILABLE or not os.path.isfile(path):
            return False
        try:
            checkpoint = torch.load(path, map_location=self._device, weights_only=False)
            self.class_names = list(checkpoint["class_names"])
            self._config = DetectorConfig(**checkpoint["config"])
            self._model = TinyCodeDetector(num_classes=len(self.class_names)).to(self._device)
            self._model.load_state_dict(checkpoint["model_state_dict"])
            self._model.eval()
            self._loaded = True
            self._last_error = ""
            return True
        except Exception as exc:
            self._loaded = False
            self._model = None
            self._config = None
            self._last_error = str(exc)
            return False

    def detect(self, frame_bgr: np.ndarray, conf_thresh: float = 0.50) -> list:
        if not self._loaded or self._model is None or self._config is None:
            return self._stub_detect(frame_bgr)
        try:
            results = self._detect_real(frame_bgr, conf_thresh)
        except Exception as exc:
            self._last_error = str(exc)
            results = []

        # Fallback: scan full frame if neural net found nothing or decoded nothing
        decoded_contents = [r["content"] for r in results if r.get("content")]
        if not decoded_contents:
            fallback = self._scan_full_frame(frame_bgr)
            # Merge: add only types not already found
            found_types = {r["class"] for r in results}
            for fb in fallback:
                if fb["class"] not in found_types or not any(
                    r["content"] for r in results if r["class"] == fb["class"]
                ):
                    results = [r for r in results if r["class"] != fb["class"]]
                    results.append(fb)
        return results

    def _scan_full_frame(self, frame_bgr: np.ndarray) -> list:
        h, w = frame_bgr.shape[:2]
        results = []

        # --- pyzbar: самый надёжный, даёт реальные координаты ---
        if PYZBAR_AVAILABLE and pyzbar_decode is not None:
            try:
                for item in pyzbar_decode(frame_bgr):
                    try:
                        text = item.data.decode("utf-8")
                    except Exception:
                        text = item.data.decode("latin-1", errors="ignore")
                    if not text:
                        continue
                    pts = item.polygon
                    if pts and len(pts) >= 2:
                        xs = [p.x for p in pts]
                        ys = [p.y for p in pts]
                        bbox = [max(0, min(xs)), max(0, min(ys)),
                                min(w, max(xs)), min(h, max(ys))]
                    else:
                        r = item.rect
                        bbox = [r.left, r.top, r.left + r.width, r.top + r.height]
                    # item.type — это ZBarSymbol enum, сравниваем через .name
                    code_type = "qrcode" if item.type == "QRCODE" else "barcode"
                    results.append({"bbox": bbox, "class": code_type,
                                    "confidence": 1.0, "content": text})
            except Exception:
                pass

        # --- cv2 QRCodeDetector с координатами (если pyzbar не нашёл QR) ---
        if not any(r["class"] == "qrcode" for r in results):
            try:
                qr_det = cv2.QRCodeDetector()
                ok, texts, pts_list, _ = qr_det.detectAndDecodeMulti(frame_bgr)
                if ok and texts:
                    for text, corners in zip(texts, pts_list):
                        if text and corners is not None:
                            c = corners.reshape(-1, 2)
                            bbox = [int(c[:, 0].min()), int(c[:, 1].min()),
                                    int(c[:, 0].max()), int(c[:, 1].max())]
                            results.append({"bbox": bbox, "class": "qrcode",
                                            "confidence": 1.0, "content": text})
            except Exception:
                pass

        # --- cv2 barcode_BarcodeDetector (если pyzbar не нашёл штрих-код) ---
        if not any(r["class"] == "barcode" for r in results):
            if hasattr(cv2, "barcode_BarcodeDetector"):
                try:
                    bc_det = cv2.barcode_BarcodeDetector()
                    ok, decoded_info, _, corners = bc_det.detectAndDecode(frame_bgr)
                    if ok and decoded_info:
                        for i, text in enumerate(decoded_info):
                            if not text:
                                continue
                            if corners is not None and i < len(corners) and corners[i] is not None:
                                pts = corners[i].reshape(-1, 2)
                                bbox = [int(pts[:, 0].min()), int(pts[:, 1].min()),
                                        int(pts[:, 0].max()), int(pts[:, 1].max())]
                            else:
                                bbox = [0, 0, w, h]
                            results.append({"bbox": bbox, "class": "barcode",
                                            "confidence": 1.0, "content": text})
                except Exception:
                    pass

        # --- pyzbar с предобработкой (масштаб + контраст) ---
        if PYZBAR_AVAILABLE and pyzbar_decode is not None:
            if not any(r["class"] == "barcode" for r in results):
                gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
                variants_with_scale = [
                    (cv2.resize(gray, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC), 0.5),
                    (cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1], 1.0),
                    (cv2.resize(
                        cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1],
                        None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC
                    ), 0.5),
                ]
                for variant, scale in variants_with_scale:
                    try:
                        for item in pyzbar_decode(variant):
                            if item.type == "QRCODE":
                                continue
                            try:
                                text = item.data.decode("utf-8")
                            except Exception:
                                text = item.data.decode("latin-1", errors="ignore")
                            if not text:
                                continue
                            pts = item.polygon
                            if pts and len(pts) >= 2:
                                xs = [p.x * scale for p in pts]
                                ys = [p.y * scale for p in pts]
                                bbox = [max(0, int(min(xs))), max(0, int(min(ys))),
                                        min(w, int(max(xs))), min(h, int(max(ys)))]
                            else:
                                r = item.rect
                                bbox = [max(0, int(r.left * scale)),
                                        max(0, int(r.top * scale)),
                                        min(w, int((r.left + r.width) * scale)),
                                        min(h, int((r.top + r.height) * scale))]
                            results.append({"bbox": bbox, "class": "barcode",
                                            "confidence": 1.0, "content": text})
                            break
                    except Exception:
                        pass
                    if any(r["class"] == "barcode" for r in results):
                        break

        return results

    @torch.no_grad() if TORCH_AVAILABLE else (lambda func: func)
    def _detect_real(self, frame_bgr: np.ndarray, conf_thresh: float) -> list:
        h, w = frame_bgr.shape[:2]
        input_size = int(self._config.input_size)

        frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        resized = cv2.resize(frame_rgb, (input_size, input_size), interpolation=cv2.INTER_LINEAR)
        tensor = torch.from_numpy(resized.astype(np.float32) / 255.0)
        tensor = tensor.permute(2, 0, 1).unsqueeze(0).to(self._device)

        outputs = self._model(tensor)
        prediction = decode_predictions(
            outputs,
            self._config,
            image_sizes=[(input_size, input_size)],
            score_threshold=conf_thresh,
        )[0]

        boxes = prediction["boxes"].detach().cpu().clone()
        scores = prediction["scores"].detach().cpu()
        labels = prediction["labels"].detach().cpu()
        if boxes.numel() > 0:
            boxes[:, [0, 2]] *= w / input_size
            boxes[:, [1, 3]] *= h / input_size

        results = []
        for box, score, label_idx in zip(boxes, scores, labels):
            x1, y1, x2, y2 = [int(round(v)) for v in box.tolist()]
            x1, y1 = max(0, x1), max(0, y1)
            x2, y2 = min(w, x2), min(h, y2)
            if x2 <= x1 or y2 <= y1:
                continue

            raw_class = self.class_names[int(label_idx.item())]
            app_class = self._normalize_class(raw_class)
            crop = self._crop_with_padding(frame_bgr, [x1, y1, x2, y2])
            content = self._decode_crop(crop, app_class)
            results.append(
                {
                    "bbox": [x1, y1, x2, y2],
                    "class": app_class,
                    "confidence": float(score.item()),
                    "content": content,
                }
            )
        return results

    def _normalize_class(self, class_name: str) -> str:
        lowered = class_name.lower()
        if lowered in {"qr", "qr_code", "qrcode"}:
            return "qrcode"
        return "barcode"

    def _crop_with_padding(self, frame_bgr: np.ndarray, box: list[int], padding_ratio: float = 0.18) -> np.ndarray:
        h, w = frame_bgr.shape[:2]
        x1, y1, x2, y2 = box
        box_w = max(1, x2 - x1)
        box_h = max(1, y2 - y1)
        pad_x = int(round(box_w * padding_ratio))
        pad_y = int(round(box_h * padding_ratio))
        cx1 = max(0, x1 - pad_x)
        cy1 = max(0, y1 - pad_y)
        cx2 = min(w, x2 + pad_x)
        cy2 = min(h, y2 + pad_y)
        return frame_bgr[cy1:max(cy1 + 1, cy2), cx1:max(cx1 + 1, cx2)]

    def _decode_crop(self, crop: np.ndarray, app_class: str) -> str:
        if app_class == "qrcode":
            return self._decode_qr(crop) or self._decode_barcode(crop) or ""
        return self._decode_barcode(crop) or self._decode_qr(crop) or ""

    def _decode_qr(self, crop: np.ndarray) -> str | None:
        if crop.size == 0:
            return None
        detector = cv2.QRCodeDetector()
        for variant in self._decode_variants(crop):
            text, _, _ = detector.detectAndDecode(variant)
            if text:
                return text
            try:
                ok, decoded, _, _ = detector.detectAndDecodeMulti(variant)
                if ok and decoded:
                    for item in decoded:
                        if item:
                            return item
            except Exception:
                pass
        return None

    def _decode_barcode(self, crop: np.ndarray) -> str | None:
        if crop.size == 0:
            return None
        for variant in self._decode_variants(crop):
            if PYZBAR_AVAILABLE and pyzbar_decode is not None:
                for item in pyzbar_decode(variant):
                    if item.type == "QRCODE":
                        continue
                    try:
                        return item.data.decode("utf-8")
                    except UnicodeDecodeError:
                        return item.data.decode("latin-1", errors="ignore")
            if hasattr(cv2, "barcode_BarcodeDetector"):
                try:
                    detector = cv2.barcode_BarcodeDetector()
                    ok, decoded_info, _, _ = detector.detectAndDecode(variant)
                    if ok and decoded_info:
                        for text in decoded_info:
                            if text:
                                return text
                except Exception:
                    pass
        return None

    def _decode_variants(self, crop: np.ndarray) -> list[np.ndarray]:
        variants = [crop]
        gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY) if crop.ndim == 3 else crop
        variants.append(gray)
        for scale in (2.0, 3.0, 4.0):
            resized = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
            variants.append(resized)
            variants.append(cv2.GaussianBlur(resized, (3, 3), 0))
            clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
            enhanced = clahe.apply(resized)
            variants.append(enhanced)
            _, otsu = cv2.threshold(enhanced, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            variants.append(otsu)
            variants.append(cv2.bitwise_not(otsu))
        return variants

    def _try_pyzbar(self, crop: np.ndarray) -> str | None:
        return self._decode_barcode(crop)

    def _stub_detect(self, frame_bgr: np.ndarray) -> list:
        h, w = frame_bgr.shape[:2]
        results = []

        if random.random() > 0.3:
            x1 = random.randint(0, max(0, w - 120))
            y1 = random.randint(0, max(0, h - 80))
            x2 = min(x1 + random.randint(100, 180), w)
            y2 = min(y1 + random.randint(60, 100), h)
            conf = round(random.uniform(0.80, 0.99), 2)
            crop = frame_bgr[y1:y2, x1:x2]
            content = self._try_pyzbar(crop) or self._STUB_BARCODE
            results.append(
                {
                    "bbox": [x1, y1, x2, y2],
                    "class": "barcode",
                    "confidence": conf,
                    "content": content,
                }
            )

        if random.random() > 0.4:
            x1 = random.randint(0, max(0, w - 100))
            y1 = random.randint(0, max(0, h - 100))
            x2 = min(x1 + random.randint(80, 130), w)
            y2 = min(y1 + random.randint(80, 130), h)
            conf = round(random.uniform(0.75, 0.99), 2)
            crop = frame_bgr[y1:y2, x1:x2]
            content = self._decode_qr(crop) or self._STUB_QR
            results.append(
                {
                    "bbox": [x1, y1, x2, y2],
                    "class": "qrcode",
                    "confidence": conf,
                    "content": content,
                }
            )

        return results

    @property
    def is_loaded(self) -> bool:
        return self._loaded

    @property
    def last_error(self) -> str:
        return self._last_error
