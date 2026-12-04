import time
from pathlib import Path

import cv2
import numpy as np
import torch
from ultralytics import YOLO

from config import CONF_THRESHOLD, MODEL_PATH


def make_thumbnail(image_bytes: bytes, max_size: int = 320, quality: int = 75) -> bytes:
    """Resize JPEG image so its longest side is at most max_size px."""
    arr = np.frombuffer(image_bytes, dtype=np.uint8)
    frame = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if frame is None:
        raise ValueError("Invalid image bytes: unable to create thumbnail")

    h, w = frame.shape[:2]
    longest = max(h, w)
    if longest > max_size:
        scale = max_size / float(longest)
        new_w = max(1, int(round(w * scale)))
        new_h = max(1, int(round(h * scale)))
        frame = cv2.resize(frame, (new_w, new_h), interpolation=cv2.INTER_AREA)

    ok, encoded = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), quality])
    if not ok:
        raise ValueError("Failed to encode JPEG thumbnail")
    return encoded.tobytes()


class YoloDetector:
    """YOLOv8n wrapper: uses CUDA GPU if available, otherwise ONNX on CPU."""

    def __init__(self, model_path: str = MODEL_PATH, conf: float = CONF_THRESHOLD):
        self.conf = conf
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.model_path = self._resolve_model_path(model_path)
        self.model = YOLO(self.model_path, task="detect")
        # Precalentamiento: el primer frame inicializa CUDA/ONNX (varios segundos) y no debe
        # contar en la latencia del celular ni en la media que viaja en el latido.
        self.model.predict(np.zeros((480, 640, 3), dtype=np.uint8), conf=self.conf, device=self.device, verbose=False)

    def _resolve_model_path(self, model_path: str) -> str:
        if self.device == "cuda":
            return model_path

        path = Path(model_path)
        if path.suffix == ".onnx":
            return str(path)

        onnx_path = path.with_suffix(".onnx")
        if not onnx_path.exists():
            pt_model = YOLO(str(path), task="detect")
            exported = pt_model.export(format="onnx", imgsz=640)
            return str(exported)
        return str(onnx_path)

    def predict_bytes(self, image_bytes: bytes) -> tuple[list[dict], float, int, int]:
        arr = np.frombuffer(image_bytes, dtype=np.uint8)
        frame = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if frame is None:
            raise ValueError("Invalid image bytes: unable to decode frame")

        height, width = frame.shape[:2]
        t0 = time.perf_counter()
        results = self.model.predict(frame, conf=self.conf, device=self.device, verbose=False)
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        detections: list[dict] = []
        if results:
            r = results[0]
            names = r.names
            for box in r.boxes:
                cls_id = int(box.cls[0])
                conf_val = round(float(box.conf[0]), 4)
                xyxy = [round(float(v), 1) for v in box.xyxy[0].tolist()]
                detections.append(
                    {
                        "label": names.get(cls_id, str(cls_id)),
                        "confidence": conf_val,
                        "bbox": xyxy,
                    }
                )

        return detections, latency_ms, width, height
