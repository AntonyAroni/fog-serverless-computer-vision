"""Lambda procesar_eventos: lee los eventos de la cola SQS y los guarda.

- Evento normal  -> tabla de eventos, con `expires_at` y `dia`; si cumple una regla de
  `cloud_aws/reglas.json`, se marca con `alert` y se publica en SNS.
- `node_heartbeat` -> tabla de nodos (ultimo latido y metricas). No se guarda como evento.

Devuelve en `batchItemFailures` solo los mensajes que fallan (ReportBatchItemFailures):
SQS los reintenta y, tras 5 intentos, van a la DLQ.

Contrato: docs/api.md.
"""

import json
import logging
import os
import re
import time
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from functools import cache
from pathlib import Path

import boto3
from botocore.exceptions import ClientError

log = logging.getLogger()
log.setLevel(logging.INFO)

OBLIGATORIOS = ("device_id", "fog_node_id", "timestamp", "event_type", "label")
TIPOS = {
    "new_detection",
    "state_change",
    "scene_cleared",
    "low_confidence",
    "heartbeat",
    "node_heartbeat",
}
# D7: UTC con milisegundos y Z. Es la clave de orden de la tabla: un formato distinto rompe los rangos.
FORMATO_TS = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$")
# Campos que pone la nube: si llegan del cliente se descartan.
CAMPOS_DE_LA_NUBE = ("expires_at", "dia", "alert", "alert_rule")

RUTA_REGLAS = Path(__file__).resolve().parent.parent / "reglas.json"


class EventoInvalido(ValueError):
    """El mensaje no cumple el contrato de docs/api.md."""


@cache
def _dynamodb():
    return boto3.resource("dynamodb")


@cache
def _sns():
    return boto3.client("sns")


@cache
def cargar_reglas(ruta: Path = RUTA_REGLAS) -> dict:
    with open(ruta, encoding="utf-8") as f:
        return json.load(f)


def validar(evento: dict) -> None:
    faltan = [c for c in OBLIGATORIOS if not isinstance(evento.get(c), str) or not evento[c]]
    if faltan:
        raise EventoInvalido(f"faltan campos obligatorios: {', '.join(faltan)}")
    if evento["event_type"] not in TIPOS:
        raise EventoInvalido(f"event_type desconocido: {evento['event_type']}")
    if not FORMATO_TS.match(evento["timestamp"]):
        raise EventoInvalido("timestamp debe tener el formato YYYY-MM-DDTHH:MM:SS.sssZ (UTC)")
    try:
        datetime.strptime(evento["timestamp"], "%Y-%m-%dT%H:%M:%S.%fZ")
    except ValueError as exc:
        raise EventoInvalido(f"timestamp no es una fecha valida: {exc}") from exc


def _minutos(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def regla_que_cumple(evento: dict, reglas: dict) -> str | None:
    """Nombre de la primera regla que cumple el evento, o None."""
    utc = datetime.strptime(evento["timestamp"], "%Y-%m-%dT%H:%M:%S.%fZ")
    local = utc + timedelta(hours=reglas.get("utc_offset_horas", -5))
    ahora = local.hour * 60 + local.minute
    confianza = Decimal(str(evento.get("confidence", 0)))

    for regla in reglas.get("reglas", []):
        if regla.get("label") and regla["label"] != evento["label"]:
            continue
        if regla.get("event_types") and evento["event_type"] not in regla["event_types"]:
            continue
        if confianza < Decimal(str(regla.get("confianza_min", 0))):
            continue
        desde, hasta = _minutos(regla.get("desde", "00:00")), _minutos(regla.get("hasta", "24:00"))
        # Si desde > hasta, la franja cruza la medianoche (ej. 22:00-06:00).
        en_franja = desde <= ahora < hasta if desde <= hasta else ahora >= desde or ahora < hasta
        if en_franja:
            return regla["nombre"]
    return None


def guardar_latido(evento: dict) -> None:
    """Actualiza la tabla de nodos. SQS no garantiza el orden: un latido viejo no pisa a uno nuevo."""
    tabla = _dynamodb().Table(os.environ["TABLA_NODOS"])
    try:
        tabla.update_item(
            Key={"fog_node_id": evento["fog_node_id"]},
            # `metrics` es palabra reservada de DynamoDB: va con alias.
            UpdateExpression="SET ultimo_latido = :ts, #m = :m",
            ConditionExpression="attribute_not_exists(ultimo_latido) OR ultimo_latido < :ts",
            ExpressionAttributeNames={"#m": "metrics"},
            ExpressionAttributeValues={":ts": evento["timestamp"], ":m": evento.get("metrics", {})},
        )
    except ClientError as exc:
        if exc.response["Error"]["Code"] != "ConditionalCheckFailedException":
            raise
        log.info("latido viejo ignorado: %s %s", evento["fog_node_id"], evento["timestamp"])


def guardar_evento(evento: dict, ahora: float) -> str | None:
    """Guarda el evento y devuelve el nombre de la regla que cumplio (o None)."""
    item = {k: v for k, v in evento.items() if k not in CAMPOS_DE_LA_NUBE and v is not None}
    dias = int(os.environ.get("DIAS_RETENCION", "30"))
    item["expires_at"] = int(ahora) + dias * 86400
    item["dia"] = evento["timestamp"][:10]

    regla = regla_que_cumple(evento, cargar_reglas())
    if regla:
        item["alert"] = "1"
        item["alert_rule"] = regla

    # Si el fog reintenta, el mismo device_id + timestamp sobrescribe el mismo registro.
    _dynamodb().Table(os.environ["TABLA_EVENTOS"]).put_item(Item=item)
    if regla:
        try:
            publicar_alerta(item, regla)
        except Exception:
            # El evento ya quedo persistido en DynamoDB; evitar reenviarlo a DLQ por fallo transitorio de SNS.
            log.exception("error publicando alerta SNS para %s (%s)", item.get("device_id"), regla)
    return regla


def publicar_alerta(item: dict, regla: str) -> None:
    hora_utc = datetime.strptime(item["timestamp"], "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=UTC)
    hora_peru = hora_utc + timedelta(hours=cargar_reglas().get("utc_offset_horas", -5))
    lineas = [
        f"Regla: {regla}",
        f"Camara: {item['device_id']}",
        f"Nodo fog: {item['fog_node_id']}",
        f"Deteccion: {item['label']} (confianza {item.get('confidence', '-')})",
        f"Hora (Peru): {hora_peru:%Y-%m-%d %H:%M:%S}",
    ]
    if item.get("s3_key"):
        lineas.append(f"Foto: {item['s3_key']}")
    _sns().publish(
        TopicArn=os.environ["TEMA_ALERTAS"],
        Subject=f"fogcv alerta: {regla}"[:100],
        Message="\n".join(lineas),
    )


def procesar(evento: dict, ahora: float) -> str:
    validar(evento)
    if evento["event_type"] == "node_heartbeat":
        guardar_latido(evento)
        return "latido"
    regla = guardar_evento(evento, ahora)
    return f"alerta:{regla}" if regla else "evento"


def handler(event, _context):
    fallidos = []
    ahora = time.time()
    for record in event.get("Records", []):
        message_id = record.get("messageId")
        try:
            evento = json.loads(record["body"], parse_float=Decimal)
            if not isinstance(evento, dict):
                raise EventoInvalido("el cuerpo no es un objeto JSON")
            resultado = procesar(evento, ahora)
            log.info(json.dumps({"messageId": message_id, "resultado": resultado}))
        except (json.JSONDecodeError, EventoInvalido) as exc:
            # No deberia pasar: API Gateway ya valida el JSON. Si pasa, que llegue a la DLQ y salte la alarma.
            log.error(json.dumps({"messageId": message_id, "error": "invalido", "detalle": str(exc)}))
            fallidos.append({"itemIdentifier": message_id})
        except Exception:
            log.exception("error procesando %s", message_id)
            fallidos.append({"itemIdentifier": message_id})
    return {"batchItemFailures": fallidos}
