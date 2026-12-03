# Módulo 2: Fog Gateway (`Python + FastAPI + YOLOv8n`)

Servicio local que corre en la laptop:

1. Recibe frames JPEG desde la capa Edge (la app Android o pruebas locales).
2. Ejecuta la inferencia **YOLOv8n**.
3. Filtra las detecciones repetidas (*debouncing* + *heartbeat*).
4. Envía únicamente los eventos relevantes a **AWS API Gateway → Lambda → DynamoDB**.

## Configuración

El fog lee su configuración de variables de entorno; la lista completa está en [`.env.example`](../.env.example).

Para enviar a AWS solo es obligatoria `AWS_EVENTS_URL`. Sin ella, el fog detecta y responde a la cámara, pero no envía eventos. La URL nunca se escribe en el código ni en el repo.

```bash
export AWS_EVENTS_URL="<url de la API>/events"      # Linux / macOS / Git Bash
```

```powershell
$env:AWS_EVENTS_URL = "<url de la API>/events"      # PowerShell
```

## Arranque rápido

Desde la carpeta `fog_gateway/`, con el entorno virtual creado (`python -m venv .venv` y `pip install -r requirements.txt`):

```bash
.venv/bin/uvicorn main:app --host 0.0.0.0 --port 8000        # Linux / macOS
.venv\Scripts\uvicorn main:app --host 0.0.0.0 --port 8000    # Windows
```

## Endpoints

- `GET /health`: estado del servicio, modelo cargado y endpoint de AWS configurado.
- `POST /infer?device_id=edge-android-01`: recibe un frame JPEG, ya sea como `multipart/form-data` en el campo `frame` o como cuerpo binario. Corre YOLOv8n y reenvía a AWS solo si hay un cambio de estado, baja confianza o heartbeat.
- `GET /metrics`: métricas en vivo para el informe.
  - frames recibidos;
  - eventos enviados a AWS;
  - `%` de invocaciones evitadas;
  - reducción de ancho de banda;
  - latencia promedio en ms.

## Prueba local de punta a punta

Con el servidor levantado en otra terminal:

```bash
.venv/bin/python test_local.py
```

Si `AWS_EVENTS_URL` está definida, la prueba también verifica que el evento llegó a DynamoDB. Si no, se salta esa parte.
