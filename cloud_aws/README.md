# Módulo 1: Cloud Serverless (`us-east-1`)

La nube del proyecto se define en [`infra/template.yaml`](../infra/template.yaml) (CloudFormation) y se despliega con GitHub Actions al fusionar en `develop` (stack `fogcv-dev`). El contrato de la API está en [`docs/api.md`](../docs/api.md).

## Flujo

1. El fog manda `POST /events` con la key `fog`. API Gateway valida el cuerpo con el JSON Schema y lo encola en SQS (responde `202`).
2. `procesar_eventos` lee la cola en lotes, guarda el evento en DynamoDB y aplica las reglas de [`reglas.json`](reglas.json). Si una regla se cumple, publica en SNS (correo).
3. Antes de cada evento con objetos, el fog pide `POST /snapshots/url` y sube la miniatura a S3 con esa URL firmada.
4. La app y el panel leen con la key `lectura`: `GET /events` y `GET /nodes`.

## Lambdas

| Carpeta | Disparador | Qué hace |
|---|---|---|
| [`procesar_eventos/`](procesar_eventos/) | Cola SQS `fogcv-<env>-eventos` | Valida cada mensaje, agrega `expires_at` (30 días) y `dia`, guarda en la tabla de eventos y aplica las reglas. Un `node_heartbeat` actualiza la tabla de nodos. Devuelve en `batchItemFailures` solo los mensajes que fallan; tras 5 intentos van a la DLQ |
| [`consultas/`](consultas/) | `GET /events` y `GET /nodes` | Lista eventos por `device_id`, `fog_node_id`, día o alertas, con `foto_url` firmada. Lista los nodos y marca `en_linea` si su último latido tiene menos de 90 s |
| [`snapshot_url/`](snapshot_url/) | `POST /snapshots/url` | Devuelve una URL firmada para subir una miniatura JPEG a S3 y la `s3_key` que el fog pone en el evento |

## Cómo se prueba

- **Sin AWS:** `pytest cloud_aws/tests` (usa `moto`). El CI lo corre en cada pull request, junto con `ruff check .` y `cfn-lint`.
- **Contra `fogcv-dev`:** URL en la salida `ApiEventosUrl` del stack y keys con `infra/obtener-api-key.ps1 dev fog|lectura`. Ver los scripts `infra/probar-fase*.ps1`.

## Prototipo (se retira en la Fase 5)

El prototipo creado a mano el 29/11/2026 (API HTTP `fog-serverless-api` sin autenticación, Lambda `fog-events-handler` y tabla `fog_detections`) se retira en la Fase 5. Sus 68 eventos quedan en [`experiments/linea_base/eventos_prototipo.json`](../experiments/linea_base/eventos_prototipo.json) y en el respaldo de DynamoDB `fog-detections-final-20261204` (se borra en la Fase 10).
