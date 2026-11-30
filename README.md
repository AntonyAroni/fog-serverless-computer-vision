# Fog Computing + AWS Serverless (Visión por Computadora)

Arquitectura modular **Edge → Fog → Cloud Serverless** para detección de objetos en tiempo real con reducción drástica de tráfico e invocaciones hacia la nube:

1. **`edge_android/`** — App **Kotlin + CameraX** que captura frames (`640x480`), comprime a JPEG y dibuja *bounding boxes* en vivo sobre la cámara.
2. **`fog_gateway/`** — Servicio **Python (FastAPI + YOLOv8n)** en laptop que realiza la inferencia local, filtra detecciones repetidas (*debouncing*) y envía únicamente eventos relevantes a AWS.
3. **`cloud_aws/`** — Backend **Serverless (`us-east-1`)** con **API Gateway HTTP API → AWS Lambda (Python 3.12) → Amazon DynamoDB (On-demand)**.
