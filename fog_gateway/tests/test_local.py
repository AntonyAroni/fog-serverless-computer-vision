"""End-to-end local test for Fog Gateway -> AWS Serverless."""

import os
import time
import urllib.request
from pathlib import Path

import httpx
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

FOG_URL = os.environ.get("FOG_URL", "http://127.0.0.1:8000")
AWS_EVENTS_URL = os.environ.get("AWS_EVENTS_URL", "")
AWS_API_KEY = os.environ.get("AWS_API_KEY", "")
SAMPLE_IMAGE_URL = "https://ultralytics.com/images/bus.jpg"
DEVICE_ID = "test-fog-local-01"


def main():
    print("1. Downloading sample image (bus.jpg)...")
    with urllib.request.urlopen(SAMPLE_IMAGE_URL, timeout=15) as resp:
        img_bytes = resp.read()
    print(f"   Image size: {len(img_bytes) / 1024:.1f} KB")

    with httpx.Client(timeout=30.0) as client:
        print("2. Checking /health...")
        h = client.get(f"{FOG_URL}/health")
        h.raise_for_status()
        print("  ", h.json())

        print("3. Sending 3 consecutive frames (3-frame stability)...")
        responses = []
        for idx in range(3):
            r = client.post(
                f"{FOG_URL}/infer",
                params={"device_id": DEVICE_ID},
                files={"frame": ("bus.jpg", img_bytes, "image/jpeg")},
            )
            r.raise_for_status()
            responses.append(r.json())
            print(f"   frame #{idx + 1}: queued={responses[-1]['queued_to_aws']} event={responses[-1]['event_type']}")

        if AWS_EVENTS_URL:
            assert responses[0]["queued_to_aws"] is False
            assert responses[1]["queued_to_aws"] is False
            assert responses[2]["queued_to_aws"] is True

        print("4. Sending 4th duplicate frame (should be filtered)...")
        r4 = client.post(
            f"{FOG_URL}/infer",
            params={"device_id": DEVICE_ID},
            files={"frame": ("bus.jpg", img_bytes, "image/jpeg")},
        )
        r4.raise_for_status()
        assert r4.json()["queued_to_aws"] is False

        print("5. Waiting for SQLite queue to drain & checking /metrics...")
        m = {}
        for _ in range(15):
            m = client.get(f"{FOG_URL}/metrics").json()
            if m.get("pendientes", 0) == 0:
                break
            time.sleep(1.0)
        print("  ", m)
        assert m["recibidos"] >= 4

        if not AWS_EVENTS_URL:
            print("6. AWS_EVENTS_URL is not set: skipping AWS check.")
            return

        print("6. Checking AWS GET /events...")
        headers = {"x-api-key": AWS_API_KEY} if AWS_API_KEY else {}
        aws_res = client.get(AWS_EVENTS_URL, params={"device_id": DEVICE_ID, "limit": 5}, headers=headers)
        print(f"   AWS status={aws_res.status_code} body={aws_res.text[:200]}")


if __name__ == "__main__":
    main()
