import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile

from aws_client import AwsQueueWorker
from config import AWS_EVENTS_URL, ENABLE_MDNS, FOG_NODE_ID, MODEL_PATH, PORT
from detector import YoloDetector, make_thumbnail
from event_filter import FogEventFilter
from mdns import MdnsAnnouncer
from queue_store import SqliteEventQueue, utc_now_iso

detector: YoloDetector | None = None
event_filter = FogEventFilter()
event_queue = SqliteEventQueue()
aws_worker = AwsQueueWorker(queue=event_queue, event_filter=event_filter)
mdns_announcer = MdnsAnnouncer(fog_node_id=FOG_NODE_ID, port=PORT) if ENABLE_MDNS else None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global detector
    if not AWS_EVENTS_URL:
        logging.getLogger("uvicorn.error").warning(
            "AWS_EVENTS_URL no está definida: el fog detecta pero no enviará eventos a AWS (ver .env.example)"
        )
    detector = YoloDetector(model_path=MODEL_PATH)
    aws_worker.start()
    # zeroconf es sincrono y no se puede llamar dentro del bucle de asyncio: va en un hilo.
    if mdns_announcer is not None:
        await asyncio.to_thread(mdns_announcer.start)
    yield
    if mdns_announcer is not None:
        await asyncio.to_thread(mdns_announcer.stop)
    aws_worker.stop()
    event_queue.close()


app = FastAPI(
    title="Fog Computing Gateway (YOLOv8n -> AWS Serverless)",
    version="2.0.0",
    lifespan=lifespan,
)


@app.get("/health")
def health():
    return {
        "status": "ok",
        "fog_node_id": FOG_NODE_ID,
        "model": detector.model_path if detector else MODEL_PATH,
        "device": detector.device if detector else "unknown",
        "aws_configured": bool(AWS_EVENTS_URL),
    }


@app.get("/metrics")
def metrics():
    return {
        "fog_node_id": FOG_NODE_ID,
        **event_filter.snapshot_metrics(
            pendientes=event_queue.pending_count(),
            descartados_db=event_queue.discarded_count(),
        ),
    }


@app.post("/infer")
def infer(
    device_id: str = Query(default="edge-android-01"),
    edge_latency_ms: float | None = Query(default=None),
    frame: UploadFile | None = File(default=None),
    form_device_id: str | None = Form(default=None),
):
    """Sync def so FastAPI runs YOLO inference in a worker thread without blocking."""
    if detector is None:
        raise HTTPException(status_code=503, detail="Detector not initialized")

    effective_device_id = form_device_id or device_id
    if frame is not None:
        image_bytes = frame.file.read()
    else:
        raise HTTPException(status_code=400, detail="Multipart field 'frame' is required")

    if not image_bytes:
        raise HTTPException(status_code=400, detail="Empty frame payload")

    try:
        detections, fog_latency_ms, frame_w, frame_h = detector.predict_bytes(image_bytes)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    event_filter.record_frame(len(image_bytes), fog_latency_ms)
    should_send, event_type, counts = event_filter.evaluate(effective_device_id, detections)

    queued_to_aws = False
    if should_send and event_type is not None and AWS_EVENTS_URL:
        top = max(detections, key=lambda d: d["confidence"], default=None)
        payload = {
            "device_id": effective_device_id,
            "fog_node_id": FOG_NODE_ID,
            "timestamp": utc_now_iso(),
            "event_type": event_type,
            "label": top["label"] if top else "none",
            "confidence": top["confidence"] if top else 0.0,
            "count": sum(counts.values()),
            "counts": counts,
            "fog_latency_ms": fog_latency_ms,
        }
        if top:
            payload["bbox"] = top["bbox"]
        if edge_latency_ms is not None:
            payload["edge_latency_ms"] = edge_latency_ms

        thumbnail = (
            make_thumbnail(image_bytes, max_size=320)
            if event_type not in ("scene_cleared", "heartbeat")
            else None
        )
        event_queue.enqueue(payload, thumbnail=thumbnail)
        aws_worker.notify()
        queued_to_aws = True

    return {
        "device_id": effective_device_id,
        "fog_node_id": FOG_NODE_ID,
        "fog_latency_ms": fog_latency_ms,
        "frame_width": frame_w,
        "frame_height": frame_h,
        "detections": detections,
        "counts": counts,
        "queued_to_aws": queued_to_aws,
        "event_type": event_type,
    }
