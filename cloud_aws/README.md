# Módulo 1: Cloud Serverless (`us-east-1`)

> **Estado:** prototipo creado a mano en la consola el 29/11/2026.
> - Se reemplaza por la infraestructura de `infra/` (CloudFormation) en las Fases 1–3 del [plan de trabajo](../PLAN_DE_TRABAJO.md).
> - Se borra en la Fase 5.
> - El contrato nuevo de la API está en [`docs/api.md`](../docs/api.md).

## Recursos del prototipo

- **Amazon DynamoDB:** tabla `fog_detections`, en modo bajo demanda. PK `device_id` (String) y SK `timestamp` (String).
- **AWS Lambda:** `fog-events-handler`.
  - Python 3.12, timeout 10 s, 128 MB y variable `TABLE_NAME=fog_detections`.
  - Su código es `lambda_function.py`.
  - Rol IAM propio con `PutItem`, `Query` y `Scan` sobre `fog_detections`.
- **Amazon API Gateway (HTTP API):** `fog-serverless-api`.
  - Etapa `$default` con despliegue automático.
  - Límite de 5 peticiones/s, con picos de 10.
  - **Sin autenticación.**

La URL de la API no se publica en el repo: va en el `.env` de cada uno, en `AWS_EVENTS_URL` (ver [`.env.example`](../.env.example)). Para obtenerla:

```bash
aws apigatewayv2 get-apis --profile fogcv --query "Items[?Name=='fog-serverless-api'].ApiEndpoint" --output text
```

`AWS_EVENTS_URL` es esa URL terminada en `/events`.

## Contrato del prototipo

- **`POST /events`**
  - Requeridos: `device_id` (string) y `label` (string).
  - Opcionales:
    - `timestamp`: string ISO-8601. Si se omite, se genera en UTC.
    - `confidence`: number.
    - `event_type`: string, por defecto `"detection"`.
    - `count`, `fog_latency_ms`, `edge_latency_ms`, `bbox`, `s3_key` y `metadata`.
  - Respuesta `201`: `{"message": "Event stored", "device_id": "...", "timestamp": "..."}`
- **`GET /events`**
  - Parámetros opcionales: `device_id` y `limit` (por defecto `20`, máximo `100`).
  - Respuesta `200`: `{"count": N, "items": [...]}`
