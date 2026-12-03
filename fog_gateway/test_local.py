"""End-to-end local test for Fog Gateway -> AWS Serverless."""

import os
import time
import urllib.request

import httpx

FOG_URL = os.environ.get("FOG_URL", "http://127.0.0.1:8000")
# La URL de la API viene del entorno (ver .env.example); si falta, se salta la verificación en AWS.
AWS_URL = os.environ.get("AWS_EVENTS_URL", "")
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

        print("3. Sending frame #1 (should forward to AWS)...")
        r1 = client.post(
            f"{FOG_URL}/infer",
            params={"device_id": DEVICE_ID},
            files={"frame": ("bus.jpg", img_bytes, "image/jpeg")},
        )
        r1.raise_for_status()
        d1 = r1.json()
        print(f"   latency={d1['fog_latency_ms']} ms | counts={d1['counts']} | forwarded={d1['forwarded_to_aws']} | event_type={d1['event_type']}")
        if AWS_URL:
            assert d1["forwarded_to_aws"] is True, "First detection should forward to AWS"

        print("4. Sending frame #2 immediately (should be debounced/filtered)...")
        r2 = client.post(
            f"{FOG_URL}/infer",
            params={"device_id": DEVICE_ID},
            files={"frame": ("bus.jpg", img_bytes, "image/jpeg")},
        )
        r2.raise_for_status()
        d2 = r2.json()
        print(f"   latency={d2['fog_latency_ms']} ms | forwarded={d2['forwarded_to_aws']} | event_type={d2['event_type']}")
        assert d2["forwarded_to_aws"] is False, "Duplicate frame should be filtered by Fog"

        print("5. Checking /metrics...")
        m = client.get(f"{FOG_URL}/metrics").json()
        print("  ", m)
        assert m["invocations_avoided_pct"] == 50.0

        if not AWS_URL:
            print("6. AWS_EVENTS_URL is not set: skipping the DynamoDB check.")
            print("\nFOG TESTS PASSED (AWS not checked).")
            return

        print("6. Verifying event arrived in AWS DynamoDB via GET /events...")
        time.sleep(1.0)
        aws_res = client.get(AWS_URL, params={"device_id": DEVICE_ID, "limit": 5})
        aws_res.raise_for_status()
        aws_data = aws_res.json()
        print(f"   AWS count={aws_data['count']}, latest={aws_data['items'][0] if aws_data['items'] else None}")
        assert aws_data["count"] >= 1, "Event should exist in DynamoDB"

    print("\nALL FOG -> AWS TESTS PASSED!")


if __name__ == "__main__":
    main()
