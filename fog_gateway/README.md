# Módulo 2: Fog Gateway (`Python + FastAPI + YOLOv8n`)

Servicio local que recibe frames JPEG desde la capa Edge (Android/Kotlin o pruebas locales), ejecuta inferencia **YOLOv8n** en la laptop, filtra detecciones repetidas (*debouncing* + *heartbeat*) y envía únicamente eventos relevantes a **AWS API Gateway → Lambda → DynamoDB**.

## Arranque Rápido
```bash
cd /home/antony/Documents/CLOUD/trabajo_final_fog_serverless/Project/fog_gateway
.venv/bin/uvicorn main:app --host 0.0.0.0 --port 8000
```

## Endpoints
- `GET /health` — Estado del servicio, modelo cargado y endpoint AWS configurado.
- `POST /infer?device_id=edge-android-01` — Recibe frame JPEG (`multipart/form-data` campo `frame` o body binario JPEG), corre YOLOv8n y reenvía a AWS solo si hay cambio de estado, baja confianza o heartbeat.
- `GET /metrics` — Métricas en vivo para el informe: frames recibidos, eventos enviados a AWS, `%` de invocaciones evitadas, reducción de ancho de banda y latencia promedio en ms.

## Prueba Local End-to-End
Con el servidor levantado en otra terminal:
```bash
.venv/bin/python test_local.py
```
