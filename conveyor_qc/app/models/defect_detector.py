from __future__ import annotations

import os
import random
from dataclasses import asdict, dataclass, fields
from typing import Any

import cv2
import numpy as np

try:
    import torch
    import torch.nn as nn
    import torch.nn.functional as F

    TORCH_AVAILABLE = True
except ImportError:
    TORCH_AVAILABLE = False


@dataclass
class DetectorConfig:
    num_classes: int
    image_size: int = 416
    strides: tuple[int, ...] = (8, 16, 32)
    fpn_channels: int = 128
    obj_loss_weight: float = 2.0
    cls_loss_weight: float = 1.0
    box_loss_weight: float = 3.0
    giou_loss_weight: float = 3.0
    focal_alpha: float = 0.25
    focal_gamma: float = 2.0
    label_smoothing: float = 0.02
    score_threshold: float = 0.30
    nms_iou_threshold: float = 0.50
    pre_nms_topk: int = 1000
    max_detections: int = 100
    min_box_size: float = 2.0
    small_object_size: float = 96.0
    medium_object_size: float = 192.0
    class_loss_weights: list[float] | None = None

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["strides"] = list(self.strides)
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "DetectorConfig":
        valid = {f.name for f in fields(cls)}
        filtered = {k: v for k, v in data.items() if k in valid}
        if "strides" in filtered:
            filtered["strides"] = tuple(int(v) for v in filtered["strides"])
        if "class_loss_weights" in filtered and filtered["class_loss_weights"] is not None:
            filtered["class_loss_weights"] = [float(v) for v in filtered["class_loss_weights"]]
        return cls(**filtered)


if TORCH_AVAILABLE:

    class ConvBNAct(nn.Module):
        def __init__(self, in_channels: int, out_channels: int, kernel_size: int = 3, stride: int = 1, groups: int = 1) -> None:
            super().__init__()
            padding = kernel_size // 2
            self.block = nn.Sequential(
                nn.Conv2d(in_channels, out_channels, kernel_size, stride, padding, groups=groups, bias=False),
                nn.BatchNorm2d(out_channels),
                nn.SiLU(inplace=True),
            )

        def forward(self, x: torch.Tensor) -> torch.Tensor:
            return self.block(x)


    class ResidualBlock(nn.Module):
        def __init__(self, channels: int, expansion: float = 0.5) -> None:
            super().__init__()
            hidden = max(16, int(channels * expansion))
            self.conv1 = ConvBNAct(channels, hidden, kernel_size=1)
            self.conv2 = ConvBNAct(hidden, channels, kernel_size=3)

        def forward(self, x: torch.Tensor) -> torch.Tensor:
            return x + self.conv2(self.conv1(x))


    class DetectionHead(nn.Module):
        def __init__(self, channels: int, num_classes: int) -> None:
            super().__init__()
            self.shared = nn.Sequential(
                ConvBNAct(channels, channels, 3),
                ConvBNAct(channels, channels, 3),
            )
            self.obj = nn.Conv2d(channels, 1, kernel_size=1)
            self.cls = nn.Conv2d(channels, num_classes, kernel_size=1)
            self.box = nn.Conv2d(channels, 4, kernel_size=1)
            self._init_biases()

        def _init_biases(self) -> None:
            nn.init.constant_(self.obj.bias, -4.6)
            nn.init.constant_(self.cls.bias, -4.6)
            nn.init.constant_(self.box.bias, 1.0)

        def forward(self, x: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
            feat = self.shared(x)
            return self.cls(feat), self.obj(feat), self.box(feat)


    class LocalDefectNet(nn.Module):
        def __init__(self, config: DetectorConfig) -> None:
            super().__init__()
            self.config = config
            c = config.fpn_channels

            self.stem = ConvBNAct(3, 32, 3, stride=2)
            self.stage1 = nn.Sequential(ConvBNAct(32, 64, 3, stride=2), ResidualBlock(64))
            self.stage2 = nn.Sequential(ConvBNAct(64, 128, 3, stride=2), ResidualBlock(128), ResidualBlock(128))
            self.stage3 = nn.Sequential(
                ConvBNAct(128, 256, 3, stride=2),
                ResidualBlock(256),
                ResidualBlock(256),
                ResidualBlock(256),
            )
            self.stage4 = nn.Sequential(ConvBNAct(256, 512, 3, stride=2), ResidualBlock(512), ResidualBlock(512))

            self.lat3 = nn.Conv2d(128, c, kernel_size=1)
            self.lat4 = nn.Conv2d(256, c, kernel_size=1)
            self.lat5 = nn.Conv2d(512, c, kernel_size=1)
            self.smooth3 = ConvBNAct(c, c, 3)
            self.smooth4 = ConvBNAct(c, c, 3)
            self.smooth5 = ConvBNAct(c, c, 3)

            self.heads = nn.ModuleList([DetectionHead(c, config.num_classes) for _ in config.strides])

        def forward(self, x: torch.Tensor) -> dict[str, Any]:
            x = self.stem(x)
            x = self.stage1(x)
            c3 = self.stage2(x)
            c4 = self.stage3(c3)
            c5 = self.stage4(c4)

            p5 = self.lat5(c5)
            p4 = self.lat4(c4) + F.interpolate(p5, size=c4.shape[-2:], mode="nearest")
            p3 = self.lat3(c3) + F.interpolate(p4, size=c3.shape[-2:], mode="nearest")
            features = [self.smooth3(p3), self.smooth4(p4), self.smooth5(p5)]
            features = features[: len(self.config.strides)]

            levels: list[dict[str, torch.Tensor | int]] = []
            cls_outputs: list[torch.Tensor] = []
            obj_outputs: list[torch.Tensor] = []
            box_outputs: list[torch.Tensor] = []
            for stride, feat, head in zip(self.config.strides, features, self.heads):
                cls, obj, box = head(feat)
                levels.append({"stride": int(stride), "cls": cls, "obj": obj, "box": box})
                cls_outputs.append(cls)
                obj_outputs.append(obj)
                box_outputs.append(box)
            return {"levels": levels, "cls": cls_outputs, "obj": obj_outputs, "box": box_outputs}


    def _as_list(value: torch.Tensor | list[torch.Tensor] | tuple[torch.Tensor, ...]) -> list[torch.Tensor]:
        if isinstance(value, torch.Tensor):
            return [value]
        return list(value)


    def _extract_levels(outputs: dict[str, Any], config: DetectorConfig) -> list[dict[str, Any]]:
        if "levels" in outputs and outputs["levels"]:
            return list(outputs["levels"])
        cls_outputs = _as_list(outputs["cls"])
        obj_outputs = _as_list(outputs["obj"])
        box_outputs = _as_list(outputs["box"])
        return [
            {"stride": int(config.strides[i]), "cls": cls, "obj": obj, "box": box}
            for i, (cls, obj, box) in enumerate(zip(cls_outputs, obj_outputs, box_outputs))
        ]


    def box_area(boxes: torch.Tensor) -> torch.Tensor:
        return (boxes[:, 2] - boxes[:, 0]).clamp(min=0) * (boxes[:, 3] - boxes[:, 1]).clamp(min=0)


    def box_iou(boxes1: torch.Tensor, boxes2: torch.Tensor, eps: float = 1e-7) -> torch.Tensor:
        if boxes1.numel() == 0 or boxes2.numel() == 0:
            return torch.zeros((boxes1.shape[0], boxes2.shape[0]), device=boxes1.device, dtype=boxes1.dtype)
        area1 = box_area(boxes1)
        area2 = box_area(boxes2)
        lt = torch.maximum(boxes1[:, None, :2], boxes2[:, :2])
        rb = torch.minimum(boxes1[:, None, 2:], boxes2[:, 2:])
        wh = (rb - lt).clamp(min=0)
        inter = wh[:, :, 0] * wh[:, :, 1]
        union = area1[:, None] + area2 - inter
        return inter / union.clamp(min=eps)


    def nms(boxes: torch.Tensor, scores: torch.Tensor, iou_threshold: float) -> torch.Tensor:
        if boxes.numel() == 0:
            return torch.empty((0,), dtype=torch.long, device=boxes.device)
        order = scores.argsort(descending=True)
        keep: list[torch.Tensor] = []
        while order.numel() > 0:
            idx = order[0]
            keep.append(idx)
            if order.numel() == 1:
                break
            ious = box_iou(boxes[idx].unsqueeze(0), boxes[order[1:]]).squeeze(0)
            order = order[1:][ious <= iou_threshold]
        return torch.stack(keep).long() if keep else torch.empty((0,), dtype=torch.long, device=boxes.device)


    def _grid_centers(height: int, width: int, stride: int, device: torch.device, dtype: torch.dtype) -> tuple[torch.Tensor, torch.Tensor]:
        ys = (torch.arange(height, device=device, dtype=dtype) + 0.5) * float(stride)
        xs = (torch.arange(width, device=device, dtype=dtype) + 0.5) * float(stride)
        yy, xx = torch.meshgrid(ys, xs, indexing="ij")
        return xx, yy


    def _decode_level_boxes(box_raw: torch.Tensor, stride: int) -> torch.Tensor:
        b, _, h, w = box_raw.shape
        distances = F.softplus(torch.nan_to_num(box_raw, nan=0.0, posinf=20.0, neginf=-20.0)).permute(0, 2, 3, 1) * float(stride)
        cx, cy = _grid_centers(h, w, stride, box_raw.device, box_raw.dtype)
        boxes = torch.empty((b, h, w, 4), device=box_raw.device, dtype=box_raw.dtype)
        boxes[..., 0] = cx.unsqueeze(0) - distances[..., 0]
        boxes[..., 1] = cy.unsqueeze(0) - distances[..., 1]
        boxes[..., 2] = cx.unsqueeze(0) + distances[..., 2]
        boxes[..., 3] = cy.unsqueeze(0) + distances[..., 3]
        return torch.nan_to_num(boxes.permute(0, 3, 1, 2).contiguous(), nan=0.0, posinf=1e6, neginf=0.0)


    @torch.no_grad()
    def decode_predictions(
        outputs: dict[str, Any],
        config: DetectorConfig,
        image_size: int | tuple[int, int] | None = None,
        score_threshold: float | None = None,
    ) -> list[dict[str, torch.Tensor]]:
        levels = _extract_levels(outputs, config)
        threshold = config.score_threshold if score_threshold is None else float(score_threshold)
        if image_size is None:
            height = width = int(config.image_size)
        elif isinstance(image_size, int):
            height = width = int(image_size)
        else:
            height, width = int(image_size[0]), int(image_size[1])

        batch_size = levels[0]["obj"].shape[0]
        per_image: list[list[tuple[torch.Tensor, torch.Tensor, torch.Tensor]]] = [[] for _ in range(batch_size)]

        for level in levels:
            cls_logit = level["cls"]
            obj_logit = level["obj"]
            box_raw = level["box"]
            stride = int(level["stride"])
            b, _, h, w = obj_logit.shape
            obj_scores = torch.sigmoid(torch.nan_to_num(obj_logit[:, 0], nan=-20.0, posinf=20.0, neginf=-20.0)).reshape(b, -1)
            cls_scores = torch.sigmoid(
                torch.nan_to_num(cls_logit.permute(0, 2, 3, 1).reshape(b, -1, config.num_classes), nan=-20.0, posinf=20.0, neginf=-20.0)
            )
            best_cls_scores, labels = cls_scores.max(dim=-1)
            scores = obj_scores * best_cls_scores

            boxes = _decode_level_boxes(box_raw, stride).permute(0, 2, 3, 1).reshape(b, -1, 4)
            boxes[..., [0, 2]] = boxes[..., [0, 2]].clamp(0.0, float(width))
            boxes[..., [1, 3]] = boxes[..., [1, 3]].clamp(0.0, float(height))
            wh = boxes[..., 2:] - boxes[..., :2]
            valid_size = (wh[..., 0] >= config.min_box_size) & (wh[..., 1] >= config.min_box_size)
            keep_mask = (scores >= threshold) & valid_size

            for image_idx in range(batch_size):
                keep = keep_mask[image_idx]
                if not keep.any():
                    continue
                img_boxes = boxes[image_idx][keep]
                img_scores = scores[image_idx][keep]
                img_labels = labels[image_idx][keep]
                if img_scores.numel() > config.pre_nms_topk:
                    top_scores, top_idx = img_scores.topk(config.pre_nms_topk)
                    img_boxes = img_boxes[top_idx]
                    img_labels = img_labels[top_idx]
                    img_scores = top_scores
                per_image[image_idx].append((img_boxes, img_scores, img_labels))

        results: list[dict[str, torch.Tensor]] = []
        for chunks in per_image:
            if not chunks:
                device = levels[0]["obj"].device
                results.append({
                    "boxes": torch.empty((0, 4), device=device),
                    "scores": torch.empty((0,), device=device),
                    "labels": torch.empty((0,), dtype=torch.long, device=device),
                })
                continue

            boxes = torch.cat([c[0] for c in chunks], dim=0)
            scores = torch.cat([c[1] for c in chunks], dim=0)
            labels = torch.cat([c[2] for c in chunks], dim=0)
            if scores.numel() > config.pre_nms_topk:
                scores, idx = scores.topk(config.pre_nms_topk)
                boxes = boxes[idx]
                labels = labels[idx]

            keep_indices: list[torch.Tensor] = []
            for label in labels.unique():
                label_mask = labels == label
                original_idx = torch.nonzero(label_mask, as_tuple=False).squeeze(1)
                kept = nms(boxes[label_mask], scores[label_mask], config.nms_iou_threshold)
                if kept.numel() > 0:
                    keep_indices.append(original_idx[kept])

            if keep_indices:
                keep = torch.cat(keep_indices, dim=0)
                boxes = boxes[keep]
                scores = scores[keep]
                labels = labels[keep]
                order = scores.argsort(descending=True)[: config.max_detections]
                boxes = boxes[order]
                scores = scores[order]
                labels = labels[order]
            else:
                boxes = boxes[:0]
                scores = scores[:0]
                labels = labels[:0]
            results.append({"boxes": boxes, "scores": scores, "labels": labels.long()})
        return results


class DefectDetector:
    _STUB_CLASSES = ["Damaged"]
    _NON_DEFECT_CLASSES = {"normal", "package", "packages", "box", "background", "no defect", "nodefect"}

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
            self._config = DetectorConfig.from_dict(checkpoint["config"])
            self._config.num_classes = len(self.class_names)

            self._model = LocalDefectNet(self._config).to(self._device)
            state_key = "ema_model_state_dict" if checkpoint.get("ema_model_state_dict") is not None else "model_state_dict"
            self._model.load_state_dict(checkpoint[state_key])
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

    def detect(self, frame_bgr: np.ndarray, conf_thresh: float = 0.15) -> list:
        if not self._loaded or self._model is None or self._config is None:
            return self._stub_detect(frame_bgr)
        try:
            return self._detect_real(frame_bgr, conf_thresh)
        except Exception as exc:
            self._last_error = str(exc)
            return []

    def _detect_real(self, frame_bgr: np.ndarray, conf_thresh: float) -> list:
        h, w = frame_bgr.shape[:2]
        input_size = int(self._config.image_size)
        threshold = max(float(conf_thresh), float(self._config.score_threshold))

        frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        resized = cv2.resize(frame_rgb, (input_size, input_size), interpolation=cv2.INTER_LINEAR)
        tensor = torch.from_numpy(resized.astype(np.float32) / 255.0)
        tensor = tensor.permute(2, 0, 1).unsqueeze(0).to(self._device)

        with torch.no_grad():
            outputs = self._model(tensor)
            prediction = decode_predictions(
                outputs,
                self._config,
                image_size=(input_size, input_size),
                score_threshold=threshold,
            )[0]

        boxes = prediction["boxes"].detach().cpu().clone()
        scores = prediction["scores"].detach().cpu()
        labels = prediction["labels"].detach().cpu()
        if boxes.numel() > 0:
            boxes[:, [0, 2]] *= w / input_size
            boxes[:, [1, 3]] *= h / input_size

        results = []
        for box, score, label_idx in zip(boxes, scores, labels):
            class_name = self.class_names[int(label_idx.item())]
            x1, y1, x2, y2 = [int(round(v)) for v in box.tolist()]
            x1, y1 = max(0, x1), max(0, y1)
            x2, y2 = min(w, x2), min(h, y2)
            if x2 <= x1 or y2 <= y1:
                continue

            conf = float(score.item())
            is_defect = self._is_defect_class(class_name)
            results.append(
                {
                    "bbox": [x1, y1, x2, y2],
                    "class": class_name,
                    "confidence": conf,
                    "is_defect": is_defect,
                }
            )
        return results

    def _is_defect_class(self, class_name: str) -> bool:
        return class_name.strip().lower() not in self._NON_DEFECT_CLASSES

    def _stub_detect(self, frame_bgr: np.ndarray) -> list:
        h, w = frame_bgr.shape[:2]
        n = random.randint(0, 2)
        results = []
        for _ in range(n):
            x1 = random.randint(0, max(0, w - 100))
            y1 = random.randint(0, max(0, h - 100))
            x2 = min(x1 + random.randint(60, 160), w)
            y2 = min(y1 + random.randint(60, 120), h)
            conf = round(random.uniform(0.50, 0.98), 2)
            cls = random.choice(self.class_names)
            results.append(
                {
                    "bbox": [x1, y1, x2, y2],
                    "class": cls,
                    "confidence": conf,
                }
            )
        return results

    @property
    def is_loaded(self) -> bool:
        return self._loaded

    @property
    def last_error(self) -> str:
        return self._last_error
