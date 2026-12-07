# Fog Computing + AWS Serverless — Visión por Computadora (`fogcv`)

Sistema de detección de objetos en tiempo real con arquitectura **Edge → Fog → Cloud Serverless** en AWS (`us-east-1`), diseñado para procesar video en red local sin enviar frames crudos a la nube y reducir costos, latencia y consumo de ancho de banda.

- **Diagramas vectoriales:** [`docs/arquitectura_completa.pdf`](docs/arquitectura_completa.pdf) · [`docs/flujo_trabajo.pdf`](docs/flujo_trabajo.pdf)
- **Contrato de API v1:** [`docs/api.md`](docs/api.md)
- **Plan de trabajo y entregas:** [`PLAN_DE_TRABAJO.md`](PLAN_DE_TRABAJO.md)

---

## 1. Arquitectura

1. **Capa Edge (`edge_android/`):** App Android en **Kotlin + CameraX** de 4 pantallas (**Cámara**, **Historial**, **Alertas** y **Ajustes**). Captura a `640×480` en JPEG (`1–5 FPS` configurable con DataStore), dibuja *bounding boxes* en vivo, descubre el nodo Fog por **mDNS (`_fogcv._tcp`)** y cambia automáticamente a **Modo sin Fog** (`POST /infer` en AWS) si el nodo local no responde.
2. **Capa Fog (`fog_gateway/`):** Servicio **Python (FastAPI + Uvicorn)** con **YOLOv8n** (`CUDA` si hay GPU o `ONNX Runtime` en CPU). Filtra ruido exigiendo **3 frames seguidos estables** (y `DEBOUNCE=4s`, `HEARTBEAT=60s`), encola eventos y miniaturas JPEG (`<= 320 px`) en **SQLite (`cola.db`)**, y un único worker drena hacia AWS con backoff exponencial y `node_heartbeat` cada `30 s`.
3. **Capa Cloud Serverless (`cloud_aws/` + `infra/`):** Desplegada con **AWS CloudFormation** (`infra/template.yaml` + `infra/bootstrap.yaml`):
   - **Amazon API Gateway REST:** Validación JSON Schema (`EventoModelo`), soporte binario `image/jpeg`, CORS y Usage Plans separados (`key-fog` y `key-lectura`).
   - **Amazon SQS + DLQ:** Desacopla `POST /events` (`202`) con reintentos (`maxReceiveCount=5`), DLQ de 14 días y alarma CloudWatch → SNS.
   - **4 AWS Lambdas:** `procesar_eventos` (guarda en DynamoDB, TTL 30 días, evalúa `cloud_aws/reglas.json` en UTC−5 y publica alertas SNS), `snapshot_url` (URL prefirmada `PUT` a S3), `consultas` (`GET /events` por GSIs sin `Scan` y `GET /nodes` con `foto_url` prefirmada), e `inferir_nube` (contenedor Docker en **ECR** con YOLOv8n ONNX para línea base y Modo sin Fog).
   - **Datos y Web Hosting:** 2 tablas **DynamoDB On-Demand** (`eventos` con 4 GSIs y TTL, `nodos`), 2 buckets **S3** (`SnapshotsBucket` privado con lifecycle de 30 días y `PanelBucket` web estático), **Amazon SNS** y **CloudWatch Dashboard**.
4. **Panel Web (`panel/`):** Sitio estático (HTML + JS modular, sin frameworks) con 5 vistas (**Arquitectura en vivo**, **En vivo**, **Nodos fog**, **Alertas** y **Fog vs nube**).

---

## 2. Cómo ejecutar cada parte

### Infraestructura en AWS (`infra/`)
```bash
# Requiere AWS CLI v2 con perfil configurado (ej. `fogcv` en us-east-1)
bash infra/desplegar.sh bootstrap   # una sola vez (OIDC, ECR, artefactos, presupuesto)
bash infra/subir-imagen.sh          # construye y sube fogcv-inferir-nube a ECR
bash infra/desplegar.sh dev         # despliega stack fogcv-dev y publica el panel S3
bash infra/desplegar.sh prod        # despliega stack fogcv-prod y publica el panel S3
```
Ver detalle completo en [`infra/README.md`](infra/README.md).

### Nodo Fog (`fog_gateway/`)
```bash
cp .env.example .env
# Completar AWS_EVENTS_URL y AWS_API_KEY (salida ApiEventosUrl y `bash infra/obtener-api-key.sh dev fog`)
cd fog_gateway
python -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn main:app --host 0.0.0.0 --port 8000
```
También disponible con `docker compose up --build` desde [`fog_gateway/docker-compose.yml`](fog_gateway/docker-compose.yml).

### App Android (`edge_android/`)
```bash
cp edge_android/local.properties.example edge_android/local.properties
# Completar sdk.dir, AWS_API_URL y AWS_API_KEY_LECTURA
cd edge_android
./gradlew assembleDebug
adb install -r app/build/outputs/apk/debug/app-debug.apk
```

### Calidad y pruebas locales
```bash
pip install -r requirements-dev.txt
ruff check .
pytest
cfn-lint infra/*.yaml
```

---

## 3. Resultados principales (Fase 9 — Experimentos)

| Experimento | Resultado clave |
|---|---|
| **Exp. 1 — Fog vs nube (748 frames)** | Fog: **16 invocaciones**, **110 KB** (≈ USD 0,006/h) · Reenviar todo: 748, 4,4 MB (≈ USD 0,27/h) · Solo nube: 748, 23,7 MB (≈ USD 0,16/h) |
| **Exp. 2 — Latencia (media / p95)** | Fog: **32,3 ms / 36,3 ms** · Nube: **300,6 ms / 317,3 ms** (+1 arranque en frío de 1 829 ms) |
| **Exp. 3 — Calidad del filtro (12 cambios)** | Prototipo (`STABILITY_FRAMES=1`): 6,44 ev/min, 5 falsos · Fog (3 frames): **5,23 ev/min, 2 falsos** |
| **Exp. 4 — Corte de red de 60 s (3 corridas)** | **0 eventos perdidos** (11 encolados/corrida), resincronización en 30,8–53,9 s |
| **Exp. 5a — Carga local sobre el Fog** | 1, 2 y 4 flujos simultáneos: atiende 5, 10 y 20 FPS con media de 38 / 44 / 66 ms |
| **Exp. 5b — Ráfaga hacia la nube** | Plan `fog` (20 req/s) frena exceso con `429` · Cola SQS máx. 22 · **0 Lambdas rechazadas · 0 en DLQ** |

Detalle de comandos y CSVs en [`experiments/README.md`](experiments/README.md) y `experiments/resultados/*.csv`.

---

## 4. Licencia

El código fuente propio de este proyecto se distribuye bajo la licencia **MIT** ([`LICENSE`](LICENSE)).  
**Nota sobre dependencias:** La librería [`ultralytics`](https://github.com/ultralytics/ultralytics) (YOLOv8n, utilizada en `fog_gateway/` y en la etapa de exportación a ONNX de `cloud_aws/inferir_nube/`) se distribuye bajo licencia **AGPL-3.0**. Si se redistribuye el sistema compilado o en contenedor incluyendo `ultralytics`, deben cumplirse las condiciones de AGPL-3.0 para dicho componente.
