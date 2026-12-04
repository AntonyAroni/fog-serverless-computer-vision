"""Lambda snapshot_url: POST /snapshots/url (integracion proxy de API Gateway).

El fog pide una URL para subir la foto de un evento y la sube directo a S3, sin pasar por la Lambda.

Cuerpo:    {"device_id": "cam-aqp-01", "timestamp": "2026-12-02T21:15:03.120Z"}
Respuesta: {"url": "<PUT prefirmado de 5 minutos>",
            "s3_key": "snapshots/cam-aqp-01/2026-12-02T21-15-03-120Z.jpg"}

El PUT debe llevar el header `Content-Type: image/jpeg` (va en la firma). Luego el fog manda el
evento con ese mismo `s3_key`, y GET /events lo devuelve con `foto_url`.

Contrato: docs/api.md.
"""

import json
import logging
import os
import re
from datetime import datetime
from functools import cache

import boto3
from botocore.config import Config

log = logging.getLogger()
log.setLevel(logging.INFO)

SEGUNDOS_URL = 300
TIPO_CONTENIDO = "image/jpeg"
# Solo caracteres seguros: device_id forma parte de la ruta en S3 (sin "/" ni "..").
DEVICE_ID = re.compile(r"^[A-Za-z0-9_\-]{1,64}$")
# D7: UTC con milisegundos y Z, igual que el `timestamp` del evento.
FORMATO_TS = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$")

CABECERAS = {"Content-Type": "application/json"}


class PeticionInvalida(ValueError):
    """El cuerpo no cumple docs/api.md: se responde 400."""


@cache
def _s3():
    # s3v4 y direccion virtual: las URLs firmadas funcionan con cualquier bucket de la region.
    return boto3.client("s3", config=Config(signature_version="s3v4", s3={"addressing_style": "virtual"}))


def respuesta(codigo: int, cuerpo: dict) -> dict:
    return {"statusCode": codigo, "headers": CABECERAS, "body": json.dumps(cuerpo)}


def clave_s3(device_id: str, timestamp: str) -> str:
    """snapshots/<device_id>/<timestamp>.jpg, con ":" y "." del timestamp cambiados por "-"."""
    return f"snapshots/{device_id}/{timestamp.replace(':', '-').replace('.', '-')}.jpg"


def leer_cuerpo(cuerpo: str | None) -> tuple[str, str]:
    try:
        datos = json.loads(cuerpo or "")
    except ValueError as exc:
        raise PeticionInvalida("el cuerpo debe ser JSON") from exc
    if not isinstance(datos, dict):
        raise PeticionInvalida("el cuerpo debe ser un objeto JSON")
    device_id, timestamp = datos.get("device_id"), datos.get("timestamp")
    if not isinstance(device_id, str) or not DEVICE_ID.match(device_id):
        raise PeticionInvalida("device_id invalido: solo letras, numeros, - y _ (maximo 64)")
    if not isinstance(timestamp, str) or not FORMATO_TS.match(timestamp):
        raise PeticionInvalida("timestamp debe tener el formato YYYY-MM-DDTHH:MM:SS.sssZ (UTC)")
    try:
        datetime.strptime(timestamp, "%Y-%m-%dT%H:%M:%S.%fZ")
    except ValueError as exc:
        raise PeticionInvalida("timestamp no es una fecha valida") from exc
    return device_id, timestamp


def handler(event, _context):
    try:
        device_id, timestamp = leer_cuerpo(event.get("body"))
    except PeticionInvalida as exc:
        return respuesta(400, {"error": "peticion invalida", "detalle": str(exc)})
    try:
        s3_key = clave_s3(device_id, timestamp)
        url = _s3().generate_presigned_url(
            "put_object",
            Params={"Bucket": os.environ["BUCKET_SNAPSHOTS"], "Key": s3_key, "ContentType": TIPO_CONTENIDO},
            ExpiresIn=SEGUNDOS_URL,
        )
    except Exception:
        log.exception("no se pudo firmar la URL")
        return respuesta(500, {"error": "error interno"})
    log.info(json.dumps({"device_id": device_id, "s3_key": s3_key}))
    return respuesta(200, {"url": url, "s3_key": s3_key})
