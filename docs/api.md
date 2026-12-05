# Contrato de la API — v1

> Fuente oficial del contrato entre el fog, la app, el panel y la nube. Reemplaza al Anexo A del [plan de trabajo](../PLAN_DE_TRABAJO.md).
> - **Estado:** acordado el 03/12/2026 (decisiones D3–D8 del plan).
> - Se implementa en las Fases 2, 3 y 6.
> - **Cambios:** solo por pull request que edite este archivo, avisando al grupo. Si un cambio rompe a quien ya consume la API, se sube la versión (v2).

Ejemplos listos para probar sin AWS: [`ejemplos/evento.json`](ejemplos/evento.json) y [`ejemplos/latido_nodo.json`](ejemplos/latido_nodo.json).

## Rutas

Todas las rutas requieren el header `x-api-key`, salvo los `OPTIONS` de CORS.

| Método y ruta | Quién la usa | Key | Destino | Respuestas |
|---|---|---|---|---|
| `POST /events` | Nodo fog | `fog` | SQS | `202` encolado · `400` inválido · `403` sin key · `429` límite |
| `POST /snapshots/url` | Nodo fog | `fog` | Lambda `snapshot_url` | `200` `{url, s3_key}` · `400` inválido |
| `GET /events` | App, panel | `lectura` | Lambda `consultas` | `200` lista · `400` parámetros inválidos |
| `GET /nodes` | Panel | `lectura` | Lambda `consultas` | `200` lista |
| `POST /infer` | App en modo sin fog, experimentos | `fog` o `lectura` | Lambda `inferir_nube` | `200` detecciones · `400` no es un JPEG |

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
  "metrics": {
    "fps": 3.1,
    "pendientes": 0,
    "latencia_media_ms": 34.2,
    "frames_recibidos": 1240,
    "eventos_enviados": 46,
    "eventos_fallidos": 0,
    "eventos_descartados": 0,
    "bytes_celular_fog": 49600000,
    "bytes_fog_nube": 1150000,
    "invocaciones_evitadas_pct": 96.29,
    "ancho_banda_ahorrado_pct": 97.68
  }
}
```

`metrics` acepta cualquier campo numérico. El fog manda estos, cada 30 s:

| Campo | Qué es |
|---|---|
| `fps` | Frames por segundo que procesa, en los últimos 10 s |
| `pendientes` | Eventos esperando en su cola SQLite (sube durante un corte de red) |
| `latencia_media_ms` | Inferencia media de YOLO por frame |
| `frames_recibidos` | Frames que recibió de los celulares |
| `eventos_enviados` | Envíos con éxito a `POST /events`, latidos incluidos |
| `eventos_fallidos` | Intentos de envío fallidos (cada reintento cuenta) |
| `eventos_descartados` | Eventos que la API rechazó con `400` |
| `bytes_celular_fog` | Bytes de los frames que llegaron de los celulares |
| `bytes_fog_nube` | Bytes que salieron hacia la nube: el JSON de cada evento y las fotos subidas a S3 |
| `invocaciones_evitadas_pct` | `(frames_recibidos − enviados − fallidos − descartados) / frames_recibidos`, en % |
| `ancho_banda_ahorrado_pct` | `1 − bytes_fog_nube / bytes_celular_fog`, en % |

Desde `frames_recibidos` en adelante son acumulados **desde que arrancó el proceso del fog**: vuelven a 0 si se reinicia. El panel (Fase 8) los usa para mostrar el ahorro del fog en vivo; con varios nodos suma los contadores antes de calcular los porcentajes.

## Consulta de eventos (`GET /events`)

Parámetros opcionales:
- `device_id`, `fog_node_id`, `label`: hasta 64 caracteres (letras, números, `-`, `_`, `.`, `:`);
- `alert=1`;
- `desde` y `hasta`, en UTC, con alguno de estos formatos:
  - `2026-12-02`: el día completo (`desde` empieza a las 00:00:00.000 y `hasta` termina a las 23:59:59.999);
  - `2026-12-02T21:15:03Z`;
  - `2026-12-02T21:15:03.120Z`;
- `limit`: de 1 a 100, por defecto 20;
- `next`: el token de paginación de la respuesta anterior, sin cambiar los demás filtros.

Índice que se usa según el filtro: `device_id` → la tabla; `fog_node_id`, `label` o `alert` → su GSI; sin filtro → `dia-timestamp`. Si llegan varios filtros, se consulta por el primero de esa lista y los demás se aplican como filtro. Nunca se hace `Scan` sobre la tabla de eventos.

Sin filtro, se consultan los días de `desde` a `hasta`, como máximo 31. Si no llega `desde`, solo hoy y ayer (o el día de `hasta` y el anterior).

Los eventos salen del más nuevo al más viejo. Cada evento con `s3_key` trae `foto_url`: una URL prefirmada para ver la foto, válida 5 minutos.

```json
{ "count": 1, "items": [ { "device_id": "cam-aqp-01", "label": "person", "foto_url": "https://...", "...": "..." } ], "next": null }
```

- `next` es `null` cuando no hay más resultados. Una página puede traer menos de `limit` eventos y aun así tener `next`: hay que seguir pidiendo hasta que llegue `null`.
- Parámetros inválidos (`limit=abc`, una fecha mal escrita, `desde` posterior a `hasta`, un `next` de otra consulta…) reciben `400`:

```json
{ "error": "parametros invalidos", "detalle": "limit debe ser un numero entre 1 y 100" }
```

## Nodos (`GET /nodes`)

```json
{ "items": [ { "fog_node_id": "fog-01", "en_linea": true, "ultimo_latido": "2026-12-02T21:15:30.000Z", "metrics": { "fps": 3.1, "pendientes": 0, "latencia_media_ms": 34.2, "...": "..." } } ] }
```

`metrics` es el del último latido del nodo (ver arriba). `en_linea` es `true` si ese latido llegó hace menos de 90 s.

## URL para subir una foto (`POST /snapshots/url`)

El fog pide la URL y sube la foto directo a S3, sin pasar por la API. Después manda el evento con ese mismo `s3_key`.

```json
{ "device_id": "cam-aqp-01", "timestamp": "2026-12-02T21:15:03.120Z" }
```

- `device_id`: hasta 64 caracteres, solo letras, números, `-` y `_` (forma parte de la ruta en S3).
- `timestamp`: el mismo del evento, en el formato de D7.

Respuesta `200`:

```json
{ "url": "https://...", "s3_key": "snapshots/cam-aqp-01/2026-12-02T21-15-03-120Z.jpg" }
```

- `url` es un `PUT` prefirmado, válido 5 minutos. **El `PUT` debe llevar el header `Content-Type: image/jpeg`**, porque va dentro de la firma: sin él, S3 responde `403`.
- `s3_key` = `snapshots/<device_id>/<timestamp>.jpg`, con los `:` y el `.` del `timestamp` cambiados por `-`.
- Las fotos se borran solas a los 30 días.

```bash
curl -X PUT -H "Content-Type: image/jpeg" --data-binary @foto.jpg "<url>"
```

## CORS

`GET /events` y `GET /nodes` responden con `Access-Control-Allow-Origin: *` (también en los errores), y su `OPTIONS` no pide API key. Así el panel web los puede llamar desde el navegador.

## Inferencia en la nube (`POST /infer`)

Solo para la línea base (D5): los experimentos "fog vs nube" y la app en modo sin fog. Existe en un stack solo si se desplegó con una imagen (`EtiquetaInferirNube`, ver [`infra/README.md`](../infra/README.md#imagen-de-inferir_nube-fase-6)).

- **Cuerpo:** el JPEG binario, con `Content-Type: image/jpeg`. Hasta unos 4,5 MB: Lambda recibe el cuerpo en base64 y su límite es 6 MB.
- **Parámetro:** `device_id` (opcional, por defecto `edge-android-01`, como en el fog): de 1 a 64 caracteres entre letras, números y `. _ : -`.
- **Keys:** `fog` o `lectura`. Con `lectura`, como máximo 5 peticiones/s (picos de 10): cada una es una Lambda de 2 GB.
- **Respuestas:** `200` detecciones · `400` el cuerpo no es una imagen, llegó con otro `Content-Type` o el `device_id` es inválido · `403` sin key · `429` límite.

Responde los mismos campos de detección que el `/infer` del fog, con las mismas clases y cajas para la misma imagen. `latency_ms` es el tiempo de inferencia dentro de la Lambda (sin la red), comparable con `fog_latency_ms` del fog:

```json
{
  "device_id": "edge-android-01",
  "detections": [ { "label": "person", "confidence": 0.8902, "bbox": [670.4, 380.6, 809.9, 879.7] } ],
  "counts": { "person": 1 },
  "frame_width": 810,
  "frame_height": 1080,
  "latency_ms": 85.2,
  "arranque_en_frio": false
}
```

`arranque_en_frio` es `true` en la primera respuesta de cada contenedor nuevo, que trae además `carga_modelo_ms` (lo que tardó en cargar el modelo). Sirve para separar los arranques en frío en el Experimento 2.

```bash
curl -X POST "<ApiUrl>/infer?device_id=cel-01" -H "x-api-key: <key>" -H "Content-Type: image/jpeg" --data-binary @bus.jpg
```
