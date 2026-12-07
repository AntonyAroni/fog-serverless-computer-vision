import json
import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from aws_client import AwsQueueWorker
from event_filter import FogEventFilter
from queue_store import SqliteEventQueue


def _sample_payload(device_id: str = "cam-1") -> dict:
    return {
        "device_id": device_id,
        "fog_node_id": "fog-01",
        "timestamp": "2026-12-03T12:00:00.000Z",
        "event_type": "new_detection",
        "label": "person",
        "confidence": 0.9,
    }


def _worker(queue, flt, handler, snapshots_url=""):
    client = httpx.Client(transport=httpx.MockTransport(handler))
    worker = AwsQueueWorker(
        queue=queue,
        event_filter=flt,
        events_url="https://example.test/events",
        snapshots_url=snapshots_url,
        api_key="test-key",
        client=client,
    )
    return worker, client


def test_429_pauses_all_sending_without_spending_an_attempt(tmp_path):
    queue = SqliteEventQueue(str(tmp_path / "cola.db"))
    flt = FogEventFilter()
    queue.enqueue(_sample_payload())
    queue.enqueue(_sample_payload("cam-2"))

    responses = iter([httpx.Response(429, text="rate limit"), httpx.Response(202), httpx.Response(202)])
    worker, client = _worker(queue, flt, lambda req: next(responses))

    assert worker.process_once(now=100.0) is True
    assert queue.pending_count() == 2 and flt.fallidos == 1
    # Pausa global: ni el primer evento ni el segundo salen durante 60 s
    assert worker.process_once(now=130.0) is False
    # El evento no gasto un intento: sigue listo apenas termina la pausa
    assert queue.peek_ready(100.0).attempts == 0
    assert worker.process_once(now=161.0) is True
    assert worker.process_once(now=161.0) is True
    assert queue.pending_count() == 0 and flt.enviados == 2
    client.close()
    queue.close()


def test_403_also_pauses(tmp_path):
    queue = SqliteEventQueue(str(tmp_path / "cola.db"))
    flt = FogEventFilter()
    queue.enqueue(_sample_payload())
    worker, client = _worker(queue, flt, lambda req: httpx.Response(403, text="Forbidden"))

    assert worker.process_once(now=0.0) is True
    assert worker.paused_until >= 60.0
    assert queue.pending_count() == 1 and queue.discarded_count() == 0
    client.close()
    queue.close()


def test_network_error_retries_with_backoff(tmp_path):
    queue = SqliteEventQueue(str(tmp_path / "cola.db"))
    flt = FogEventFilter()
    queue.enqueue(_sample_payload())

    def handler(req):
        raise httpx.ConnectError("sin internet")

    worker, client = _worker(queue, flt, handler)
    assert worker.process_once(now=0.0) is True
    item = queue.peek_ready(10_000.0)
    assert item.attempts == 1
    # backoff de 2 s con +-20 %: no esta listo al instante
    assert queue.peek_ready(1.5) is None
    client.close()
    queue.close()


def test_event_is_sent_without_photo_after_repeated_snapshot_failures(tmp_path):
    queue = SqliteEventQueue(str(tmp_path / "cola.db"))
    flt = FogEventFilter()
    queue.enqueue(_sample_payload(), thumbnail=b"jpeg")
    sent = []

    def handler(req):
        if req.url.path.endswith("/snapshots/url"):
            return httpx.Response(200, json={"url": "https://s3.test/put", "s3_key": "snapshots/cam-1/x.jpg"})
        if req.url.host == "s3.test":
            return httpx.Response(500)
        sent.append(req)
        return httpx.Response(202)

    worker, client = _worker(queue, flt, handler, snapshots_url="https://example.test/snapshots/url")
    t = 0.0
    for _ in range(3):
        worker.process_once(now=t)
        t += 200.0
    assert queue.pending_count() == 0 and len(sent) == 1
    import json as _json
    assert "s3_key" not in _json.loads(sent[0].content)
    client.close()
    queue.close()


def test_only_one_node_heartbeat_stays_pending(tmp_path):
    queue = SqliteEventQueue(str(tmp_path / "cola.db"))
    flt = FogEventFilter()
    queue.enqueue(_sample_payload())

    def handler(req):
        raise httpx.ConnectError("sin internet")

    worker, client = _worker(queue, flt, handler)
    worker.node_heartbeat_seconds = 30.0
    for t in (30.0, 60.0, 90.0, 120.0):
        worker._maybe_enqueue_node_heartbeat(t)
    # el evento + un unico latido (el mas reciente)
    assert queue.pending_count() == 2
    client.close()
    queue.close()


def test_node_heartbeat_carries_fog_savings(tmp_path):
    queue = SqliteEventQueue(str(tmp_path / "cola.db"))
    flt = FogEventFilter()
    for _ in range(10):
        flt.record_frame(1000, 10.0)
    flt.record_sent(200)

    worker, client = _worker(queue, flt, lambda req: httpx.Response(202))
    worker.node_heartbeat_seconds = 30.0
    worker._maybe_enqueue_node_heartbeat(30.0)
    latido = queue.peek_ready(30.0)
    assert latido.payload["event_type"] == "node_heartbeat"
    m = latido.payload["metrics"]
    assert m["frames_recibidos"] == 10
    assert m["eventos_enviados"] == 1
    assert m["eventos_fallidos"] == 0 and m["eventos_descartados"] == 0
    assert m["bytes_celular_fog"] == 10_000 and m["bytes_fog_nube"] == 200
    assert m["invocaciones_evitadas_pct"] == 90.0
    assert m["ancho_banda_ahorrado_pct"] == 98.0
    # La API rechaza (400) un latido con algo que no sea numero en metrics.
    assert all(isinstance(v, int | float) and not isinstance(v, bool) for v in m.values())
    client.close()
    queue.close()


def test_photo_bytes_count_as_traffic_to_the_cloud(tmp_path):
    queue = SqliteEventQueue(str(tmp_path / "cola.db"))
    flt = FogEventFilter()
    foto = b"j" * 5000
    queue.enqueue(_sample_payload(), thumbnail=foto)
    eventos = []

    def handler(req):
        if req.url.path.endswith("/snapshots/url"):
            return httpx.Response(200, json={"url": "https://s3.test/put", "s3_key": "snapshots/cam-1/x.jpg"})
        if req.url.host == "s3.test":
            return httpx.Response(200)
        eventos.append(json.loads(req.content))
        return httpx.Response(202)

    worker, client = _worker(queue, flt, handler, snapshots_url="https://example.test/snapshots/url")
    assert worker.process_once(now=0.0)
    assert len(eventos) == 1 and eventos[0]["s3_key"] == "snapshots/cam-1/x.jpg"
    # La foto (PUT directo a S3) mas el JSON del evento.
    assert flt.bytes_to_cloud == len(foto) + len(json.dumps(eventos[0]).encode("utf-8"))
    client.close()
    queue.close()


def test_queue_survives_restart(tmp_path):
    db = str(tmp_path / "cola.db")
    queue = SqliteEventQueue(db)
    queue.enqueue(_sample_payload())
    queue.close()
    queue2 = SqliteEventQueue(db)
    assert queue2.pending_count() == 1
    queue2.close()


def test_queue_discards_on_400(tmp_path):
    db_file = tmp_path / "cola.db"
    queue = SqliteEventQueue(str(db_file))
    flt = FogEventFilter()
    queue.enqueue(_sample_payload())

    transport = httpx.MockTransport(lambda req: httpx.Response(400, text="bad payload"))
    client = httpx.Client(transport=transport)

    worker = AwsQueueWorker(
        queue=queue,
        event_filter=flt,
        events_url="https://example.test/events",
        snapshots_url="",
        api_key="test-key",
        client=client,
    )

    assert worker.process_once(now=10.0) is True
    assert queue.pending_count() == 0
    assert queue.discarded_count() == 1
    assert flt.descartados == 1
    client.close()
    queue.close()


def test_recovery_resets_backoff_on_remaining_pending_events(tmp_path):
    queue = SqliteEventQueue(str(tmp_path / "cola.db"))
    flt = FogEventFilter()
    queue.enqueue(_sample_payload("cam-1"))
    queue.enqueue(_sample_payload("cam-2"))

    calls = 0

    def handler(req):
        nonlocal calls
        calls += 1
        if calls <= 2:
            raise httpx.ConnectError("corte")
        return httpx.Response(202)

    worker, client = _worker(queue, flt, handler)
    # Ambos eventos fallan y quedan con next_retry_ts > 100
    assert worker.process_once(now=100.0) is True
    assert worker.process_once(now=100.0) is True
    # Supongamos que cam-2 quedo diferido a +30s pero cam-1 se recupera en +10s
    queue.reschedule(2, 3, 130.0)
    assert worker.process_once(now=110.0) is True  # cam-1 exito (202) -> resetea cam-2
    assert worker.process_once(now=110.0) is True  # cam-2 sale de inmediato sin esperar a 130.0
    assert queue.pending_count() == 0 and flt.enviados == 2
    client.close()
    queue.close()
