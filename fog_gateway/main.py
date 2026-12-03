import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from fastapi import FastAPI, File, Form, HTTPException, Query, Request, UploadFile

from aws_client import AwsEventsClient
from config import AWS_EVENTS_URL, MODEL_PATH
from detector import YoloDetector
from event_filter import FogEventFilter

detector: YoloDetector | None = None
event_filter = FogEventFilter()
aws_client = AwsEventsClient()


@asynccontextmanager
async def lifespan(app: FastAPI):
    global detector
    if not AWS_EVENTS_URL:
        logging.getLogger("uvicorn.error").warning(
            "AWS_EVENTS_URL no está definida: el fog detecta pero no enviará eventos a AWS (ver .env.example)"
        )
    detector = YoloDetector(model_path=MODEL_PATH)
    yield
    await aws_client.close()


app = FastAPI(
    title="Fog Computing Gateway (YOLOv8n -> AWS Serverless)",
    version="1.0.0",
    lifespan=lifespan,
)


@app.get("/health")
def health():
    return {
        "status": "ok",
        "model": MODEL_PATH,
        "aws_endpoint": AWS_EVENTS_URL,
    }


@app.get("/metrics")
def metrics():
    return event_filter.snapshot_metrics(buffered_events=len(aws_client.buffer))


@app.post("/infer")
async def infer(
    request: Request,
    device_id: str = Query(default="edge-android-01"),
    edge_latency_ms: float | None = Query(default=None),
    frame: UploadFile | None = File(default=None),
    form_device_id: str | None = Form(default=None),
):
    if detector is None:
        raise HTTPException(status_code=503, detail="Detector not initialized")

    effective_device_id = form_device_id or device_id
    if frame is not None:
        image_bytes = await frame.read()
    else:
        image_bytes = await request.body()

    if not image_bytes:
        raise HTTPException(status_code=400, detail="Empty frame payload")

    try:
        detections, fog_latency_ms, frame_w, frame_h = detector.predict_bytes(image_bytes)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    event_filter.record_frame(len(image_bytes), fog_latency_ms)
    should_send, event_type, counts = event_filter.evaluate(effective_device_id, detections)

    forwarded_to_aws = False
    if should_send and event_type is not None:
        top = max(detections, key=lambda d: d["confidence"], default=None)
        payload = {
            "device_id": effective_device_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "label": top["label"] if top else "none",
            "confidence": top["confidence"] if top else 0.0,
            "event_type": event_type,
            "count": sum(counts.values()),
            "fog_latency_ms": fog_latency_ms,
            "bbox": top["bbox"] if top else None,
            "metadata": {"counts": counts},
        }
        if edge_latency_ms is not None:
            payload["edge_latency_ms"] = edge_latency_ms

        forwarded_to_aws, sent_bytes = await aws_client.send_event(payload)
        if forwarded_to_aws:
            event_filter.record_cloud_send(sent_bytes)

    return {
        "device_id": effective_device_id,
        "fog_latency_ms": fog_latency_ms,
        "frame_width": frame_w,
        "frame_height": frame_h,
        "detections": detections,
        "counts": counts,
        "forwarded_to_aws": forwarded_to_aws,
        "event_type": event_type,
    }
