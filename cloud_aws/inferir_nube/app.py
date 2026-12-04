"""Lambda inferir_nube (Fase 6): `POST /infer`, detección con YOLOv8n en la nube.

Solo es la línea base (D5): para comparar "fog vs nube" en los experimentos y para el modo sin fog
de la app. En operación normal el video no sale de la red local.

Recibe un JPEG binario (API Gateway lo entrega en base64 porque `image/jpeg` está registrado como
tipo binario) y responde lo mismo que el `/infer` del fog (contrato en docs/api.md).
"""

import base64
import binascii
import json
import os
import re
import time
from collections import Counter

from inferir_nube.yolo_onnx import DetectorOnnx

RUTA_MODELO = os.environ.get("MODEL_PATH", "/opt/modelo/yolov8n.onnx")
CONF_THRESHOLD = float(os.environ.get("CONF_THRESHOLD", "0.25"))
DEVICE_ID_POR_DEFECTO = "edge-android-01"  # el mismo que el fog
DEVICE_ID_VALIDO = re.compile(r"^[A-Za-z0-9._:-]{1,64}$")

_detector = None
# Cada contenedor nuevo arranca en frío: la primera respuesta lo marca (Experimento 2).
_arranque_en_frio = True
_carga_modelo_ms = None


def _obtener_detector():
    global _detector, _carga_modelo_ms
    if _detector is None:
        t0 = time.perf_counter()
        _detector = DetectorOnnx(RUTA_MODELO, conf=CONF_THRESHOLD)
        _carga_modelo_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return _detector


# El modelo se carga en la fase de inicio de la Lambda (fuera del handler) para que el arranque
# en frío quede en "Init Duration" y no se cobre en cada petición. En los tests no hay modelo.
if os.path.exists(RUTA_MODELO):
    _obtener_detector()


def _respuesta(codigo: int, cuerpo: dict) -> dict:
    return {
        "statusCode": codigo,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(cuerpo, ensure_ascii=False),
    }


def _error(codigo: int, mensaje: str) -> dict:
    return _respuesta(codigo, {"error": mensaje})


def _leer_imagen(event: dict) -> bytes:
    cuerpo = event.get("body") or ""
    if event.get("isBase64Encoded"):
        try:
            return base64.b64decode(cuerpo, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise ValueError("El cuerpo no es base64 válido") from exc
    # Sin base64, API Gateway no lo trató como binario: el Content-Type no era image/jpeg.
    raise ValueError("El cuerpo debe ser un JPEG con Content-Type: image/jpeg")


def handler(event, context):
    global _arranque_en_frio
    arranque_en_frio, _arranque_en_frio = _arranque_en_frio, False

    parametros = event.get("queryStringParameters") or {}
    device_id = parametros.get("device_id") or DEVICE_ID_POR_DEFECTO
    if not DEVICE_ID_VALIDO.match(device_id):
        return _error(400, "device_id inválido: 1 a 64 caracteres (letras, números, . _ : -)")

    try:
        imagen = _leer_imagen(event)
        detecciones, latencia_ms, ancho, alto = _obtener_detector().detectar(imagen)
    except ValueError as exc:
        return _error(400, str(exc))

    cuerpo = {
        "device_id": device_id,
        "detections": detecciones,
        "counts": dict(Counter(d["label"] for d in detecciones)),
        "frame_width": ancho,
        "frame_height": alto,
        "latency_ms": latencia_ms,
        "arranque_en_frio": arranque_en_frio,
    }
    if arranque_en_frio and _carga_modelo_ms is not None:
        cuerpo["carga_modelo_ms"] = _carga_modelo_ms
    print(json.dumps({"device_id": device_id, "bytes": len(imagen), "latency_ms": latencia_ms,
                      "detecciones": len(detecciones), "arranque_en_frio": arranque_en_frio}))
    return _respuesta(200, cuerpo)
