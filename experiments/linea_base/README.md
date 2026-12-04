# Línea base: eventos del prototipo

`eventos_prototipo.json` es la exportación completa de la tabla `fog_detections` del prototipo. Se hizo el 03/12/2026 con:

```bash
aws dynamodb scan --table-name fog_detections --profile fogcv --output json
```

> La tabla `fog_detections` se retira en la Fase 5. Este JSON y el respaldo de DynamoDB `fog-detections-final-20261204` son las únicas copias de esos eventos.

## Qué contiene

- **68 eventos, todos del 30/11/2026:**
  - 66 del celular (`edge-android-01`);
  - 1 de `fog_gateway/test_local.py` (`test-fog-local-01`);
  - 1 de una prueba con `curl` (`test-curl-01`).
- **Tipos:** 58 `state_change`, 8 `new_detection` y 2 `scene_cleared`.
- **Frecuencia:** con la cámara encendida, el fog mandó un evento cada ~4,2 s (mediana), prácticamente el `DEBOUNCE_SECONDS` de 4 s. Es decir, el filtro dejaba pasar el parpadeo de YOLO. Este es el "antes" del Experimento 3.

## Formato

Es el JSON de DynamoDB, con tipos (`{"S": "..."}` para texto y `{"N": "..."}` para números). Para leerlo con Python:

```python
import json
from boto3.dynamodb.types import TypeDeserializer

d = TypeDeserializer()
items = json.load(open("eventos_prototipo.json", encoding="utf-8"))["Items"]
eventos = [{k: d.deserialize(v) for k, v in it.items()} for it in items]
```
