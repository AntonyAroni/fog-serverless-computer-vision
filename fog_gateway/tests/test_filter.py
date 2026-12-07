import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from event_filter import FogEventFilter


def _det(label: str = "person", conf: float = 0.9) -> dict:
    return {"label": label, "confidence": conf, "bbox": [10.0, 10.0, 100.0, 100.0]}


def test_requires_three_consecutive_frames_before_sending():
    flt = FogEventFilter(debounce_seconds=4.0, heartbeat_seconds=60.0, low_conf_max=0.70, stability_frames=3, forward_all=False)
    # 2 frames only -> should NOT trigger
    assert flt.evaluate("cam-1", [_det()], now=10.0) == (False, None, {"person": 1})
    assert flt.evaluate("cam-1", [_det()], now=10.5) == (False, None, {"person": 1})
    # 3rd consecutive frame -> triggers new_detection
    assert flt.evaluate("cam-1", [_det()], now=11.0) == (True, "new_detection", {"person": 1})


def test_transient_glitch_resets_stability_streak():
    flt = FogEventFilter(debounce_seconds=4.0, heartbeat_seconds=60.0, low_conf_max=0.70, stability_frames=3, forward_all=False)
    flt.evaluate("cam-1", [_det()], now=1.0)
    flt.evaluate("cam-1", [_det()], now=2.0)
    # Glitch frame with empty detections resets streak
    assert flt.evaluate("cam-1", [], now=3.0) == (False, None, {})
    assert flt.evaluate("cam-1", [_det()], now=4.0) == (False, None, {"person": 1})


def test_still_low_confidence_scene_does_not_spam_every_4s():
    flt = FogEventFilter(debounce_seconds=4.0, heartbeat_seconds=60.0, low_conf_max=0.70, stability_frames=3, forward_all=False)
    low = [_det("cup", 0.50)]
    flt.evaluate("cam-1", low, now=1.0)
    flt.evaluate("cam-1", low, now=2.0)
    assert flt.evaluate("cam-1", low, now=3.0) == (True, "low_confidence", {"cup": 1})

    # Same scene 10s later (< heartbeat 60s) -> must NOT resend
    assert flt.evaluate("cam-1", low, now=13.0) == (False, None, {"cup": 1})
    # After heartbeat_seconds (60s) -> sends heartbeat
    assert flt.evaluate("cam-1", low, now=64.0) == (True, "heartbeat", {"cup": 1})


def test_scene_cleared_also_requires_three_frames():
    flt = FogEventFilter(debounce_seconds=4.0, heartbeat_seconds=60.0, low_conf_max=0.70, stability_frames=3, forward_all=False)
    for t in (1.0, 2.0, 3.0):
        flt.evaluate("cam-1", [_det()], now=t)

    assert flt.evaluate("cam-1", [], now=10.0) == (False, None, {})
    assert flt.evaluate("cam-1", [], now=11.0) == (False, None, {})
    assert flt.evaluate("cam-1", [], now=12.0) == (True, "scene_cleared", {})


def test_forward_all_sends_every_frame():
    flt = FogEventFilter(forward_all=True)
    assert flt.evaluate("cam-1", [_det()], now=1.0) == (True, "new_detection", {"person": 1})
    assert flt.evaluate("cam-1", [_det()], now=1.1) == (True, "new_detection", {"person": 1})
    assert flt.evaluate("cam-1", [], now=1.2) == (True, "scene_cleared", {})


def test_failed_and_discarded_not_counted_as_avoided():
    flt = FogEventFilter()
    for _ in range(10):
        flt.record_frame(1000, 10.0)
    flt.record_sent(200)
    flt.record_failed()
    flt.record_discarded()

    m = flt.snapshot_metrics(pendientes=1)
    assert m["recibidos"] == 10
    assert m["enviados"] == 1
    assert m["fallidos"] == 1
    assert m["descartados"] == 1
    assert m["pendientes"] == 1
    assert m["invocations_avoided_pct"] == 70.0


def test_fps_is_current_window_not_lifetime_average():
    flt = FogEventFilter()
    flt._start_ts = 0.0
    for i in range(30):  # 3 fps durante 10 s
        flt.record_frame(1000, 10.0, now=i / 3)
    assert 2.5 <= flt.current_fps(now=10.0) <= 3.1
    # camara parada 30 s: el fps cae a 0, no se queda en un promedio historico
    assert flt.current_fps(now=40.0) == 0.0


def test_bandwidth_reduction_never_negative():
    flt = FogEventFilter()
    flt.record_frame(100, 5.0)
    flt.record_sent(500)
    m = flt.snapshot_metrics()
    assert m["bandwidth_reduction_pct"] == 0.0
