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


def test_queue_retries_on_429_and_succeeds_later(tmp_path):
    db_file = tmp_path / "cola.db"
    queue = SqliteEventQueue(str(db_file))
    flt = FogEventFilter()
    queue.enqueue(_sample_payload())

    responses = iter([httpx.Response(429, text="rate limit"), httpx.Response(202, json={"ok": True})])
    transport = httpx.MockTransport(lambda req: next(responses))
    client = httpx.Client(transport=transport)

    worker = AwsQueueWorker(
        queue=queue,
        event_filter=flt,
        events_url="https://example.test/events",
        snapshots_url="",
        api_key="test-key",
        client=client,
    )

    assert worker.process_once(now=100.0) is True
    assert queue.pending_count() == 1
    assert flt.fallidos == 1

    # Before backoff expires (delay=2s -> 102.0), nothing is ready
    assert worker.process_once(now=101.0) is False

    # After backoff expires -> 202 succeeds and deletes from cola
    assert worker.process_once(now=103.0) is True
    assert queue.pending_count() == 0
    assert flt.enviados == 1
    client.close()
    queue.close()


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
