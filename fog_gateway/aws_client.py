import json
import logging
import random
import threading
import time

import httpx

from config import AWS_API_KEY, AWS_EVENTS_URL, AWS_SNAPSHOTS_URL, FOG_NODE_ID, NODE_HEARTBEAT_SECONDS
from event_filter import FogEventFilter
from queue_store import QueuedEvent, SqliteEventQueue, utc_now_iso

logger = logging.getLogger("fog.aws_worker")

# 403 (key mala o ausente) y 429 (limite del plan de uso) no son culpa del evento:
# se pausa todo el envio y el evento no gasta un intento.
PAUSE_ON_AUTH_OR_LIMIT_SECONDS = 60.0
# Tras este numero de intentos fallidos, el evento se manda sin foto antes que perderlo.
MAX_SNAPSHOT_ATTEMPTS = 3
PAUSE_CODES = (403, 429)


class _PauseSending(Exception):
    """La API respondio 403 o 429: hay que pausar todo el envio."""

    def __init__(self, status_code: int, where: str):
        super().__init__(f"HTTP {status_code} en {where}")
        self.status_code = status_code


def _backoff(attempts: int) -> float:
    """Backoff exponencial 2, 4, 8... hasta 60 s, con +-20 % de azar."""
    base = min(float(2 ** min(attempts, 6)), 60.0)
    return base * random.uniform(0.8, 1.2)


class AwsQueueWorker:
    """Single background worker that drains SqliteEventQueue with exponential backoff."""

    def __init__(
        self,
        queue: SqliteEventQueue,
        event_filter: FogEventFilter,
        events_url: str = AWS_EVENTS_URL,
        snapshots_url: str = AWS_SNAPSHOTS_URL,
        api_key: str = AWS_API_KEY,
        fog_node_id: str = FOG_NODE_ID,
        node_heartbeat_seconds: float = NODE_HEARTBEAT_SECONDS,
        client: httpx.Client | None = None,
    ):
        self.queue = queue
        self.event_filter = event_filter
        self.events_url = events_url
        self.snapshots_url = snapshots_url
        self.api_key = api_key
        self.fog_node_id = fog_node_id
        self.node_heartbeat_seconds = node_heartbeat_seconds

        self._client = client or httpx.Client(timeout=8.0)
        self._owns_client = client is None
        self._stop_event = threading.Event()
        self._wake_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._last_heartbeat_ts = 0.0
        self.paused_until = 0.0

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._last_heartbeat_ts = time.monotonic()
        self._thread = threading.Thread(target=self._run_loop, name="aws-queue-worker", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        self._wake_event.set()
        if self._thread is not None:
            self._thread.join(timeout=5.0)
        if self._owns_client:
            self._client.close()

    def notify(self) -> None:
        self._wake_event.set()

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["x-api-key"] = self.api_key
        return headers

    def _maybe_enqueue_node_heartbeat(self, now: float) -> None:
        if not self.events_url:
            return
        if now - self._last_heartbeat_ts < self.node_heartbeat_seconds:
            return
        self._last_heartbeat_ts = now
        snap = self.event_filter.snapshot_metrics(
            pendientes=self.queue.pending_count(),
            descartados_db=self.queue.discarded_count(),
        )
        hb_payload = {
            "device_id": self.fog_node_id,
            "fog_node_id": self.fog_node_id,
            "timestamp": utc_now_iso(),
            "event_type": "node_heartbeat",
            "label": "none",
            "metrics": {
                "fps": snap["fps"],
                "pendientes": snap["pendientes"],
                "latencia_media_ms": snap["avg_fog_latency_ms"],
                # Ahorro del fog desde que arranco el proceso: el panel lo muestra en vivo (Fase 8).
                "frames_recibidos": snap["recibidos"],
                "eventos_enviados": snap["enviados"],
                "eventos_fallidos": snap["fallidos"],
                "eventos_descartados": snap["descartados"],
                "bytes_celular_fog": snap["bytes_from_edge"],
                "bytes_fog_nube": snap["bytes_to_cloud"],
                "invocaciones_evitadas_pct": snap["invocations_avoided_pct"],
                "ancho_banda_ahorrado_pct": snap["bandwidth_reduction_pct"],
            },
        }
        # Un solo latido pendiente: en un corte largo no se acumulan cientos.
        self.queue.replace_heartbeat(hb_payload)

    def _upload_snapshot(self, event: QueuedEvent) -> str | None:
        if not event.thumbnail or not self.snapshots_url:
            return None
        req_body = {
            "device_id": event.payload["device_id"],
            "timestamp": event.payload["timestamp"],
        }
        resp = self._client.post(self.snapshots_url, json=req_body, headers=self._headers())
        if resp.status_code in PAUSE_CODES:
            raise _PauseSending(resp.status_code, "snapshots/url")
        if resp.status_code == 400:
            logger.warning("Snapshot URL rejected (400): %s", resp.text)
            return None
        resp.raise_for_status()
        data = resp.json()
        put_url = data["url"]
        s3_key = data["s3_key"]

        put_resp = self._client.put(
            put_url,
            content=event.thumbnail,
            headers={"Content-Type": "image/jpeg"},
        )
        put_resp.raise_for_status()
        # La foto tambien sale del fog hacia la nube: cuenta para el ancho de banda.
        self.event_filter.record_uploaded(len(event.thumbnail))
        return s3_key

    def process_once(self, now: float | None = None) -> bool:
        """Process at most one ready event from SQLite. Returns True if an item was handled."""
        if not self.events_url:
            return False

        ts = time.monotonic() if now is None else now
        if ts < self.paused_until:
            return False
        item = self.queue.peek_ready(ts)
        if item is None:
            return False

        payload = dict(item.payload)
        try:
            if item.thumbnail and "s3_key" not in payload:
                try:
                    s3_key = self._upload_snapshot(item)
                except httpx.HTTPError as exc:
                    if item.attempts + 1 < MAX_SNAPSHOT_ATTEMPTS:
                        raise
                    logger.warning("Foto del evento %s fallo %s veces (%s): se envia sin foto",
                                   item.row_id, item.attempts + 1, exc)
                    s3_key = None
                if s3_key:
                    payload["s3_key"] = s3_key

            raw_bytes = len(json.dumps(payload).encode("utf-8"))
            resp = self._client.post(self.events_url, json=payload, headers=self._headers())

            if 200 <= resp.status_code < 300:
                self.queue.mark_sent(item.row_id)
                self.queue.reset_pending_retries()
                self.event_filter.record_sent(raw_bytes)
                return True

            if resp.status_code == 400:
                self.queue.discard(item.row_id, payload, resp.status_code, resp.text[:500])
                self.event_filter.record_discarded()
                logger.warning("Evento %s descartado (400): %s", item.row_id, resp.text)
                return True

            if resp.status_code in PAUSE_CODES:
                raise _PauseSending(resp.status_code, "events")

            # 5xx u otro codigo: el evento reintenta con backoff exponencial
            self._retry_later(item, ts, f"HTTP {resp.status_code}")
            return True

        except _PauseSending as exc:
            self.paused_until = ts + PAUSE_ON_AUTH_OR_LIMIT_SECONDS
            self.event_filter.record_failed()
            logger.warning("%s: envio pausado %.0f s (revisa AWS_API_KEY o el limite del plan de uso)",
                           exc, PAUSE_ON_AUTH_OR_LIMIT_SECONDS)
            return True

        except httpx.HTTPError as exc:
            self._retry_later(item, ts, f"error de red ({exc})")
            return True

    def _retry_later(self, item: QueuedEvent, ts: float, reason: str) -> None:
        attempts = item.attempts + 1
        delay = _backoff(attempts)
        self.queue.reschedule(item.row_id, attempts, ts + delay)
        self.event_filter.record_failed()
        logger.warning("Evento %s: %s; reintento en %.1fs", item.row_id, reason, delay)

    def _run_loop(self) -> None:
        while not self._stop_event.is_set():
            now = time.monotonic()
            self._maybe_enqueue_node_heartbeat(now)
            handled = self.process_once(now)
            if not handled:
                self._wake_event.wait(timeout=0.5)
                self._wake_event.clear()
