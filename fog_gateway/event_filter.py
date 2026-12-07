import threading
import time
from collections import Counter, deque
from dataclasses import dataclass, field

from config import DEBOUNCE_SECONDS, FORWARD_ALL, HEARTBEAT_SECONDS, LOW_CONF_MAX, STABILITY_FRAMES


@dataclass
class DeviceState:
    last_sent_counts: dict[str, int] = field(default_factory=dict)
    last_sent_ts: float = 0.0
    candidate_counts: dict[str, int] | None = None
    candidate_streak: int = 0


FPS_WINDOW_SECONDS = 10.0


class FogEventFilter:
    """Filters transient noise (N-frame stability) and tracks Fog-vs-Cloud metrics."""

    def __init__(
        self,
        debounce_seconds: float = DEBOUNCE_SECONDS,
        heartbeat_seconds: float = HEARTBEAT_SECONDS,
        low_conf_max: float = LOW_CONF_MAX,
        stability_frames: int = STABILITY_FRAMES,
        forward_all: bool = FORWARD_ALL,
    ):
        self.debounce_seconds = debounce_seconds
        self.heartbeat_seconds = heartbeat_seconds
        self.low_conf_max = low_conf_max
        self.stability_frames = max(1, stability_frames)
        self.forward_all = forward_all

        self._lock = threading.Lock()
        self._states: dict[str, DeviceState] = {}
        self._start_ts = time.monotonic()
        # Momentos de los frames de los ultimos FPS_WINDOW_SECONDS, para el fps actual del latido.
        self._frame_times: deque[float] = deque()

        self.recibidos = 0
        self.enviados = 0
        self.fallidos = 0
        self.descartados = 0
        self.bytes_from_edge = 0
        self.bytes_to_cloud = 0
        self.total_fog_latency_ms = 0.0

    def record_frame(self, frame_bytes: int, fog_latency_ms: float, now: float | None = None) -> None:
        ts = time.monotonic() if now is None else now
        with self._lock:
            self._frame_times.append(ts)
            self._trim_frames(ts)
            self.recibidos += 1
            self.bytes_from_edge += frame_bytes
            self.total_fog_latency_ms += fog_latency_ms

    def _trim_frames(self, ts: float) -> None:
        while self._frame_times and ts - self._frame_times[0] > FPS_WINDOW_SECONDS:
            self._frame_times.popleft()

    def current_fps(self, now: float | None = None) -> float:
        """Frames por segundo de los ultimos FPS_WINDOW_SECONDS (0 si la camara esta parada)."""
        ts = time.monotonic() if now is None else now
        with self._lock:
            self._trim_frames(ts)
            window = min(FPS_WINDOW_SECONDS, max(ts - self._start_ts, 0.001))
            return round(len(self._frame_times) / window, 2)

    def record_sent(self, payload_bytes: int) -> None:
        with self._lock:
            self.enviados += 1
            self.bytes_to_cloud += payload_bytes

    def record_uploaded(self, nbytes: int) -> None:
        """Bytes que salen hacia la nube sin ser un evento (la foto que se sube directo a S3)."""
        with self._lock:
            self.bytes_to_cloud += nbytes

    def record_failed(self) -> None:
        with self._lock:
            self.fallidos += 1

    def record_discarded(self) -> None:
        with self._lock:
            self.descartados += 1

    def evaluate(
        self,
        device_id: str,
        detections: list[dict],
        now: float | None = None,
    ) -> tuple[bool, str | None, dict[str, int]]:
        """Decide if detections warrant a cloud event."""
        ts = time.monotonic() if now is None else now
        counts = dict(Counter(d["label"] for d in detections))

        with self._lock:
            state = self._states.setdefault(device_id, DeviceState())

            if self.forward_all:
                state.last_sent_counts = counts
                state.last_sent_ts = ts
                return True, ("new_detection" if counts else "scene_cleared"), counts

            # Track consecutive frames with identical counts
            if counts == state.candidate_counts:
                state.candidate_streak += 1
            else:
                state.candidate_counts = counts
                state.candidate_streak = 1

            elapsed = ts - state.last_sent_ts

            # State changed and remained stable for N consecutive frames
            if counts != state.last_sent_counts:
                if state.candidate_streak >= self.stability_frames and (
                    state.last_sent_ts == 0.0 or elapsed >= self.debounce_seconds
                ):
                    if not counts:
                        event_type = "scene_cleared"
                    elif not state.last_sent_counts:
                        top_conf = max(d["confidence"] for d in detections)
                        event_type = "low_confidence" if top_conf <= self.low_conf_max else "new_detection"
                    else:
                        top_conf = max(d["confidence"] for d in detections)
                        event_type = "low_confidence" if top_conf <= self.low_conf_max else "state_change"

                    state.last_sent_counts = counts
                    state.last_sent_ts = ts
                    return True, event_type, counts
                return False, None, counts

            # Scene unchanged with objects: send periodic heartbeat only after heartbeat_seconds
            if counts and elapsed >= self.heartbeat_seconds:
                state.last_sent_ts = ts
                return True, "heartbeat", counts

            return False, None, counts

    def snapshot_metrics(self, pendientes: int = 0, descartados_db: int | None = None) -> dict:
        fps = self.current_fps()
        with self._lock:
            descartados = self.descartados if descartados_db is None else max(self.descartados, descartados_db)
            # Failed and discarded events do NOT count as avoided invocations
            non_avoided = self.enviados + self.fallidos + descartados
            avoided = max(self.recibidos - non_avoided, 0)
            avoided_pct = round((avoided / self.recibidos) * 100.0, 2) if self.recibidos else 0.0
            avg_latency = round(self.total_fog_latency_ms / self.recibidos, 2) if self.recibidos else 0.0
            bw_reduction = (
                max(0.0, round((1.0 - (self.bytes_to_cloud / self.bytes_from_edge)) * 100.0, 2))
                if self.bytes_from_edge
                else 0.0
            )
            return {
                "recibidos": self.recibidos,
                "enviados": self.enviados,
                "fallidos": self.fallidos,
                "pendientes": pendientes,
                "descartados": descartados,
                "invocations_avoided_pct": avoided_pct,
                "bytes_from_edge": self.bytes_from_edge,
                "bytes_to_cloud": self.bytes_to_cloud,
                "bandwidth_reduction_pct": bw_reduction,
                "avg_fog_latency_ms": avg_latency,
                "fps": fps,
            }
