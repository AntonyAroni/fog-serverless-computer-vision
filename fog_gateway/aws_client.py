import json
from collections import deque

import httpx

from config import AWS_EVENTS_URL


class AwsEventsClient:
    """Async HTTP client with an in-memory retry queue for offline resilience."""

    def __init__(self, endpoint_url: str = AWS_EVENTS_URL, max_buffer: int = 200):
        self.endpoint_url = endpoint_url
        self.buffer: deque[dict] = deque(maxlen=max_buffer)
        self._client = httpx.AsyncClient(timeout=5.0)

    async def close(self) -> None:
        await self._client.aclose()

    async def send_event(self, payload: dict) -> tuple[bool, int]:
        """Send event (and flush any buffered ones). Returns (sent_ok, payload_bytes)."""
        raw_bytes = len(json.dumps(payload).encode("utf-8"))
        try:
            resp = await self._client.post(self.endpoint_url, json=payload)
            if 200 <= resp.status_code < 300:
                await self._flush_buffer()
                return True, raw_bytes
        except httpx.HTTPError:
            pass

        self.buffer.append(payload)
        return False, 0

    async def _flush_buffer(self) -> None:
        while self.buffer:
            item = self.buffer[0]
            try:
                resp = await self._client.post(self.endpoint_url, json=item)
                if 200 <= resp.status_code < 300:
                    self.buffer.popleft()
                else:
                    break
            except httpx.HTTPError:
                break
