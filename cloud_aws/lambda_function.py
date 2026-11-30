import json
import os
from datetime import datetime, timezone
from decimal import Decimal
import boto3
from boto3.dynamodb.conditions import Key

TABLE_NAME = os.environ.get("TABLE_NAME", "fog_detections")
dynamodb = boto3.resource("dynamodb")
table = dynamodb.Table(TABLE_NAME)

CORS_HEADERS = {
    "Content-Type": "application/json",
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Methods": "GET,POST,OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type,Authorization",
}


class DecimalEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, Decimal):
            return float(obj)
        return super().default(obj)


def response(status_code: int, body: dict) -> dict:
    return {
        "statusCode": status_code,
        "headers": CORS_HEADERS,
        "body": json.dumps(body, cls=DecimalEncoder),
    }


def lambda_handler(event, context):
    # Support HTTP API v2 (requestContext.http.method) and REST API (httpMethod)
    http_method = (
        event.get("requestContext", {}).get("http", {}).get("method")
        or event.get("httpMethod")
        or "POST"
    )

    if http_method == "OPTIONS":
        return response(200, {"message": "OK"})

    if http_method == "GET":
        return handle_get(event)

    if http_method == "POST":
        return handle_post(event)

    return response(405, {"error": f"Method {http_method} not allowed"})


def handle_post(event: dict) -> dict:
    raw_body = event.get("body")
    if not raw_body:
        return response(400, {"error": "Missing request body"})

    try:
        payload = json.loads(raw_body, parse_float=Decimal)
    except json.JSONDecodeError as exc:
        return response(400, {"error": f"Invalid JSON: {exc}"})

    device_id = payload.get("device_id")
    if not device_id or not isinstance(device_id, str):
        return response(400, {"error": "Field 'device_id' (string) is required"})

    timestamp = payload.get("timestamp")
    if timestamp is None:
        timestamp = datetime.now(timezone.utc).isoformat()
    else:
        timestamp = str(timestamp)

    label = payload.get("label")
    if not label or not isinstance(label, str):
        return response(400, {"error": "Field 'label' (string) is required"})

    item = {
        "device_id": device_id,
        "timestamp": timestamp,
        "label": label,
        "confidence": payload.get("confidence", Decimal("0")),
        "event_type": str(payload.get("event_type", "detection")),
    }

    for optional_key in ("count", "fog_latency_ms", "edge_latency_ms", "bbox", "s3_key", "metadata"):
        if optional_key in payload and payload[optional_key] is not None:
            item[optional_key] = payload[optional_key]

    table.put_item(Item=item)

    return response(
        201,
        {
            "message": "Event stored",
            "device_id": device_id,
            "timestamp": timestamp,
        },
    )


def handle_get(event: dict) -> dict:
    params = event.get("queryStringParameters") or {}
    device_id = params.get("device_id")
    limit = min(int(params.get("limit", 20)), 100)

    if device_id:
        res = table.query(
            KeyConditionExpression=Key("device_id").eq(device_id),
            ScanIndexForward=False,
            Limit=limit,
        )
        items = res.get("Items", [])
    else:
        res = table.scan(Limit=limit)
        items = res.get("Items", [])

    return response(200, {"count": len(items), "items": items})
