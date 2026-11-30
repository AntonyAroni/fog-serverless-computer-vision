# Módulo 1: Cloud Serverless (`us-east-1`)

Backend **NoOps** desplegado en la cuenta `202373502962` (`us-east-1`).

## Recursos Desplegados
- **Amazon DynamoDB:** Tabla `fog_detections` (`On-demand`, PK: `device_id` String, SK: `timestamp` String).
- **AWS Lambda:** `fog-events-handler` (`Python 3.12`, Timeout `10 s`, Memoria `128 MB`, Env `TABLE_NAME=fog_detections`).
  - Rol IAM: `fog-events-handler-role-aqqftsie` con política inline `DynamoDBFogDetectionsAccess` (`PutItem`, `Query`, `Scan` sobre `fog_detections`).
- **Amazon API Gateway (HTTP API v2):** `fog-serverless-api` (ID: `hmzr0nrpoh`, Stage `$default` con auto-deploy).
  - **Invoke URL:** `https://hmzr0nrpoh.execute-api.us-east-1.amazonaws.com`

## Contrato de API
- **`POST /events`**
  - Requeridos: `device_id` (string), `label` (string).
  - Opcionales: `timestamp` (string ISO-8601; si se omite se genera en UTC), `confidence` (number), `event_type` (string, default `"detection"`), `count`, `fog_latency_ms`, `edge_latency_ms`, `bbox`, `s3_key`, `metadata`.
  - Respuesta `201`: `{"message": "Event stored", "device_id": "...", "timestamp": "..."}`
- **`GET /events`**
  - Query params opcionales: `device_id`, `limit` (default `20`, máx `100`).
  - Respuesta `200`: `{"count": N, "items": [...]}`
