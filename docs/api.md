# Contrato de la API — v1

> Fuente oficial del contrato entre el fog, la app, el panel y la nube. Reemplaza al Anexo A del [plan de trabajo](../PLAN_DE_TRABAJO.md).
> - **Estado:** propuesta. Queda acordado cuando el grupo confirme las decisiones D3–D8 del plan.
> - Se implementa en las Fases 2, 3 y 6.
> - El prototipo que funciona hoy usa otro contrato, descrito en [`cloud_aws/README.md`](../cloud_aws/README.md).
> - **Cambios:** solo por pull request que edite este archivo, avisando al grupo. Si un cambio rompe a quien ya consume la API, se sube la versión (v2).

Ejemplos listos para probar sin AWS: [`ejemplos/evento.json`](ejemplos/evento.json) y [`ejemplos/latido_nodo.json`](ejemplos/latido_nodo.json).

## Rutas

Todas las rutas requieren el header `x-api-key`, salvo los `OPTIONS` de CORS.

| Método y ruta | Quién la usa | Key | Destino | Respuestas |
|---|---|---|---|---|
| `POST /events` | Nodo fog | `fog` | SQS | `202` encolado · `400` inválido · `403` sin key · `429` límite |
| `POST /snapshots/url` | Nodo fog | `fog` | Lambda `snapshot_url` | `200` `{url, s3_key}` |
| `GET /events` | App, panel | `lectura` | Lambda `consultas` | `200` lista · `400` parámetros inválidos |
| `GET /nodes` | Panel | `lectura` | Lambda `consultas` | `200` lista |
| `POST /infer` | App en modo sin fog, experimentos | `fog` o `lectura` | Lambda `inferir_nube` | `200` detecciones |

## Evento (`POST /events`)

```json
{
  "device_id": "cam-aqp-01",
  "fog_node_id": "fog-01",
  "timestamp": "2026-12-02T21:15:03.120Z",
  "event_type": "new_detection",
  "label": "person",
  "confidence": 0.91,
  "count": 1,
  "bbox": [112.0, 40.5, 388.2, 470.0],
  "counts": {"person": 1},
  "fog_latency_ms": 38.4,
  "edge_latency_ms": 12.1,
  "s3_key": "snapshots/cam-aqp-01/2026-12-02T21-15-03-120Z.jpg"
}
```

- **Campos obligatorios:** `device_id`, `fog_node_id`, `timestamp`, `event_type` y `label`. Los demás son opcionales.
- **`timestamp`:**
  - lo pone el fog, en UTC, con formato `YYYY-MM-DDTHH:MM:SS.sssZ`;
  - si el fog reintenta un envío, el mismo `timestamp` sobrescribe el mismo registro en vez de duplicarlo.
- **`event_type`:**
  - `new_detection`;
  - `state_change`;
  - `scene_cleared`: la escena quedó vacía, con `label` = `"none"`;
  - `low_confidence`;
  - `heartbeat`: la escena sigue con objetos y sin cambios;
  - `node_heartbeat`: latido del nodo, ver abajo.
- **La nube agrega:**
  - `expires_at`: número, en segundos epoch, a 30 días;
  - `dia`: `YYYY-MM-DD`;
  - si el evento cumple una regla, `alert` = `"1"` y `alert_rule` = nombre de la regla.

## Latido del nodo

Va por la misma ruta `POST /events`. La nube lo guarda en la tabla de nodos, no en la de eventos.

```json
{
  "device_id": "fog-01",
  "fog_node_id": "fog-01",
  "timestamp": "2026-12-02T21:15:30.000Z",
  "event_type": "node_heartbeat",
  "label": "none",
  "metrics": {"fps": 3.1, "pendientes": 0, "latencia_media_ms": 34.2}
}
```

## Consulta de eventos (`GET /events`)

Parámetros opcionales:
- `device_id`, `fog_node_id`, `label`;
- `alert=1`;
- `desde` y `hasta`, en ISO-8601 UTC;
- `limit`: de 1 a 100, por defecto 20;
- `next`: el token de paginación de la respuesta anterior.

Índice que se usa según el filtro: `device_id` → la tabla; `fog_node_id`, `label` o `alert` → su GSI; sin filtro → `dia-timestamp` (hoy y ayer). Si llegan varios filtros, se consulta por el primero de esa lista y los demás se aplican como filtro.

```json
{ "count": 1, "items": [ { "device_id": "cam-aqp-01", "label": "person", "foto_url": "https://...", "...": "..." } ], "next": null }
```

## Nodos (`GET /nodes`)

```json
{ "items": [ { "fog_node_id": "fog-01", "en_linea": true, "ultimo_latido": "2026-12-02T21:15:30.000Z", "metrics": { "fps": 3.1, "pendientes": 0, "latencia_media_ms": 34.2 } } ] }
```

## Inferencia en la nube (`POST /infer`)

Cuerpo: JPEG binario con `Content-Type: image/jpeg`. Parámetro: `device_id`. Responde lo mismo que el `/infer` del fog:

```json
{ "detections": [ { "label": "person", "confidence": 0.91, "bbox": [112.0, 40.5, 388.2, 470.0] } ], "counts": { "person": 1 }, "frame_width": 640, "frame_height": 480, "latency_ms": 180.5 }
```
