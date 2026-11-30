import time
from collections import Counter
from dataclasses import dataclass, field

from config import DEBOUNCE_SECONDS, HEARTBEAT_SECONDS, LOW_CONF_MAX


@dataclass
class DeviceState:
    last_counts: dict[str, int] = field(default_factory=dict)
    last_sent_ts: float = 0.0


class FogEventFilter:
    """Filters redundant frames and tracks Fog-vs-Cloud metrics."""

    def __init__(
        self,
        debounce_seconds: float = DEBOUNCE_SECONDS,
        heartbeat_seconds: float = HEARTBEAT_SECONDS,
        low_conf_max: float = LOW_CONF_MAX,
    ):
        self.debounce_seconds = debounce_seconds
        self.heartbeat_seconds = heartbeat_seconds
        self.low_conf_max = low_conf_max
        self._states: dict[str, DeviceState] = {}

        # Metrics for final report
        self.frames_received = 0
        self.bytes_from_edge = 0
        self.events_forwarded = 0
        self.bytes_to_cloud = 0
        self.total_fog_latency_ms = 0.0

    def record_frame(self, frame_bytes: int, fog_latency_ms: float) -> None:
        self.frames_received += 1
        self.bytes_from_edge += frame_bytes
        self.total_fog_latency_ms += fog_latency_ms

    def record_cloud_send(self, payload_bytes: int) -> None:
        self.events_forwarded += 1
        self.bytes_to_cloud += payload_bytes

    def evaluate(self, device_id: str, detections: list[dict]) -> tuple[bool, str | None, dict[str, int]]:
        """Decide if detections warrant an AWS invocation."""
        now = time.monotonic()
        state = self._states.setdefault(device_id, DeviceState())
        counts = dict(Counter(d["label"] for d in detections))

        if not detections:
            # Emit a single state_change when scene becomes empty after having objects
            if state.last_counts and (now - state.last_sent_ts) >= self.debounce_seconds:
                state.last_counts = {}
                state.last_sent_ts = now
                return True, "scene_cleared", counts
            return False, None, counts

        elapsed = now - state.last_sent_ts

        if counts != state.last_counts and elapsed >= self.debounce_seconds:
            event_type = "new_detection" if not state.last_counts else "state_change"
            state.last_counts = counts
            state.last_sent_ts = now
            return True, event_type, counts

        top_conf = max(d["confidence"] for d in detections)
        if top_conf <= self.low_conf_max and elapsed >= self.debounce_seconds:
            state.last_counts = counts
            state.last_sent_ts = now
            return True, "low_confidence", counts

        if elapsed >= self.heartbeat_seconds:
            state.last_counts = counts
            state.last_sent_ts = now
            return True, "heartbeat", counts

        return False, None, counts

    def snapshot_metrics(self, buffered_events: int = 0) -> dict:
        avoided = max(self.frames_received - self.events_forwarded, 0)
        avoided_pct = (
            round((avoided / self.frames_received) * 100.0, 2)
            if self.frames_received
            else 0.0
        )
        avg_latency = (
            round(self.total_fog_latency_ms / self.frames_received, 2)
            if self.frames_received
            else 0.0
        )
        bandwidth_reduction_pct = (
            round((1.0 - (self.bytes_to_cloud / self.bytes_from_edge)) * 100.0, 2)
            if self.bytes_from_edge
            else 0.0
        )
        return {
            "frames_received": self.frames_received,
            "events_forwarded_to_aws": self.events_forwarded,
            "invocations_avoided_pct": avoided_pct,
            "bytes_from_edge": self.bytes_from_edge,
            "bytes_to_cloud": self.bytes_to_cloud,
            "bandwidth_reduction_pct": bandwidth_reduction_pct,
            "avg_fog_latency_ms": avg_latency,
            "buffered_events": buffered_events,
        }
