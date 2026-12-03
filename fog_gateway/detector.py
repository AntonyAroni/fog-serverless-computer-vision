import time

import cv2
import numpy as np
from ultralytics import YOLO

from config import CONF_THRESHOLD, MODEL_PATH


class YoloDetector:
    """Thin wrapper around Ultralytics YOLOv8n (PyTorch or ONNX)."""

    def __init__(self, model_path: str = MODEL_PATH, conf: float = CONF_THRESHOLD):
        self.model_path = model_path
        self.conf = conf
        self.model = YOLO(model_path, task="detect")

    def predict_bytes(self, image_bytes: bytes) -> tuple[list[dict], float, int, int]:
        arr = np.frombuffer(image_bytes, dtype=np.uint8)
        frame = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if frame is None:
            raise ValueError("Invalid image bytes: unable to decode frame")

        height, width = frame.shape[:2]
        t0 = time.perf_counter()
        results = self.model.predict(frame, conf=self.conf, verbose=False)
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
