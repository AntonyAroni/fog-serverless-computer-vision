# Módulo 2: Fog Gateway (`Python + FastAPI + YOLOv8n`)

Servicio que corre en la laptop entre el celular y AWS:

1. Recibe frames JPEG del celular en `POST /infer` y le devuelve las cajas al instante.
2. Detecta objetos con **YOLOv8n**: con CUDA si hay GPU NVIDIA; si no, con el modelo exportado a ONNX en CPU.
3. Filtra el ruido: un cambio cuenta solo si se mantiene `STABILITY_FRAMES` frames seguidos (3 por defecto).
4. Guarda cada evento en una **cola SQLite** (`cola.db`) que sobrevive a cortes de internet y reinicios.
5. Un **único enviador** de fondo vacía la cola hacia `POST /events` de la API `fogcv-<env>`, con la foto subida a S3.
6. Manda un **latido del nodo** cada 30 s (FPS, eventos pendientes, latencia media y sus cifras de ahorro), que se ve en `GET /nodes` y en el panel. Los campos están en [`docs/api.md`](../docs/api.md#latido-del-nodo).
7. Se anuncia en la red local por **mDNS** como `_fogcv._tcp`, para que la app lo encuentre sola.

## Configuración

El fog lee el `.env` de la raíz del repo (copiado de [`.env.example`](../.env.example)). Para enviar a AWS hacen falta:

| Variable | De dónde sale |
| --- | --- |
| `AWS_EVENTS_URL` | Salida `ApiEventosUrl` del stack `fogcv-dev` |
| `AWS_API_KEY` | `infra/obtener-api-key.ps1 dev fog` (o `.sh`) |
| `FOG_NODE_ID` | Un nombre para esta laptop; vacío = `fog-<nombre del equipo>` |

Sin `AWS_EVENTS_URL`, el fog detecta y responde al celular, pero no envía nada. La URL y la key nunca van al repo.

## Arranque rápido (Windows)

Desde `fog_gateway/`:

```powershell
py -m venv .venv
# Con GPU NVIDIA, primero PyTorch con CUDA:
.\.venv\Scripts\python -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cu128
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\uvicorn main:app --host 0.0.0.0 --port 8000 --workers 1
```

En Linux o macOS es igual con `.venv/bin/`. Siempre `--workers 1`: dos procesos tendrían dos enviadores sobre la misma cola.

**WSL2:** por defecto tiene una IP interna que el celular no alcanza y el mDNS no sale a la red local. Corre el fog en Windows o activa `networkingMode=mirrored` en `.wslconfig`.

**Docker:** `docker compose up --build` desde `fog_gateway/`. Pensado para Linux; en Windows y macOS el mDNS no funciona dentro del contenedor (ver `docker-compose.yml`).

## Endpoints

- `POST /infer?device_id=<id>`: frame JPEG en el campo `frame` de un `multipart/form-data`. Responde las detecciones y si el frame generó un evento (`queued_to_aws`).
- `GET /health`: `fog_node_id`, modelo, dispositivo (`cuda` o `cpu`) y si AWS está configurado.
- `GET /metrics`: `recibidos`, `enviados`, `fallidos`, `pendientes`, `descartados`, `fps` (últimos 10 s), latencia media, % de invocaciones evitadas y reducción de ancho de banda. Lo que sale hacia la nube cuenta el JSON de cada evento y las fotos subidas a S3.

## Qué hace el enviador con cada respuesta

| Respuesta de la API | Qué pasa con el evento |
| --- | --- |
| `202` | Se borra de la cola |
| `400` | Pasa a la tabla `descartados` de `cola.db` (el evento no cumple el contrato) |
| `403` o `429` | Se pausa **todo** el envío 60 s; el evento no gasta un intento |
| Sin red, timeout o `5xx` | Reintento con backoff exponencial (2, 4, 8… hasta 60 s) |
| La foto falla 3 veces | El evento se manda sin `s3_key` antes que perderlo |

## Pruebas

```powershell
# Tests unitarios (sin cámara, YOLO ni AWS), desde la raíz del repo:
pytest fog_gateway/tests
# Prueba manual de punta a punta, con el fog levantado en otra terminal:
.\.venv\Scripts\python tests\test_local.py
```

Para probar dos nodos en una sola laptop, levanta una segunda instancia con otro `FOG_NODE_ID`, `SQLITE_DB_PATH` y puerto:

```powershell
$env:FOG_NODE_ID = "fog-02"; $env:SQLITE_DB_PATH = "cola-fog02.db"; $env:FOG_PORT = "8001"
.\.venv\Scripts\uvicorn main:app --host 0.0.0.0 --port 8001 --workers 1
```
