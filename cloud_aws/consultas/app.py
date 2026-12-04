"""Lambda consultas: GET /events y GET /nodes (integracion proxy de API Gateway).

GET /events
- Elige el indice segun el filtro (docs/api.md): device_id -> tabla; fog_node_id, label o alert -> su GSI;
  sin filtro -> GSI dia-timestamp, dia por dia (hoy y ayer, o los dias de desde..hasta).
- Si llegan varios filtros, consulta por el primero de esa lista y aplica los demas como filtro.
- Nunca hace Scan sobre la tabla de eventos. Ordena del mas nuevo al mas viejo y pagina con `next`.
- Cada evento con `s3_key` se devuelve con `foto_url`: URL prefirmada GET de 5 minutos.

GET /nodes
- Scan de la tabla de nodos (es pequena: una fila por laptop). `en_linea` si el ultimo latido
  tiene menos de 90 s.

Contrato: docs/api.md.
"""

import base64
import binascii
import json
import logging
import os
import re
import time
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from functools import cache

import boto3
from boto3.dynamodb.conditions import Attr, Key
from botocore.config import Config

log = logging.getLogger()
log.setLevel(logging.INFO)

LIMIT_DEFECTO = 20
LIMIT_MAXIMO = 100
SEGUNDOS_FOTO_URL = 300
SEGUNDOS_EN_LINEA = 90
# Como maximo se recorren estos dias en la consulta sin filtro: los eventos expiran a los 30 dias.
DIAS_MAXIMOS = 31
# Tope de llamadas a DynamoDB por peticion, para que un filtro muy selectivo no recorra toda la tabla.
# Si se alcanza, se devuelven los eventos encontrados y `next` para seguir.
CONSULTAS_MAXIMAS = 10

# Filtros que eligen el indice, en orden de prioridad (docs/api.md).
FILTROS_INDICE = (
    ("device_id", None),
    ("fog_node_id", "fog_node_id-timestamp"),
    ("label", "label-timestamp"),
    ("alert", "alert-timestamp"),
)
INDICE_DIA = "dia-timestamp"

TEXTO = re.compile(r"^[A-Za-z0-9_.:\-]{1,64}$")
# Fechas aceptadas en desde/hasta (UTC): 2026-12-02, 2026-12-02T21:15:03Z o 2026-12-02T21:15:03.120Z
FECHA = re.compile(r"^\d{4}-\d{2}-\d{2}$")
FECHA_HORA = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{3})?Z$")

CABECERAS = {
    "Content-Type": "application/json",
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "Content-Type,x-api-key",
    "Access-Control-Allow-Methods": "GET,OPTIONS",
}


class ParametroInvalido(ValueError):
    """Un parametro de la consulta no cumple docs/api.md: se responde 400."""


@cache
def _dynamodb():
    return boto3.resource("dynamodb")


@cache
def _s3():
    # s3v4 y direccion virtual: las URLs firmadas funcionan con cualquier bucket de la region.
    return boto3.client("s3", config=Config(signature_version="s3v4", s3={"addressing_style": "virtual"}))


def _json(valor):
    if isinstance(valor, Decimal):
        return int(valor) if valor == valor.to_integral_value() else float(valor)
    raise TypeError(f"no se puede convertir {type(valor)} a JSON")


def respuesta(codigo: int, cuerpo: dict) -> dict:
    return {"statusCode": codigo, "headers": CABECERAS, "body": json.dumps(cuerpo, default=_json)}


# ---------- Parametros ----------


def _fecha(nombre: str, valor: str, fin_del_dia: bool) -> str:
    """Normaliza desde/hasta al formato de la clave de orden: YYYY-MM-DDTHH:MM:SS.sssZ (D7)."""
    if FECHA.match(valor):
        texto = valor + ("T23:59:59.999Z" if fin_del_dia else "T00:00:00.000Z")
    elif FECHA_HORA.match(valor):
        texto = valor if "." in valor else valor[:-1] + (".999Z" if fin_del_dia else ".000Z")
    else:
        raise ParametroInvalido(f"{nombre} debe ser una fecha UTC: YYYY-MM-DD o YYYY-MM-DDTHH:MM:SS[.sss]Z")
    try:
        datetime.strptime(texto, "%Y-%m-%dT%H:%M:%S.%fZ")
    except ValueError as exc:
        raise ParametroInvalido(f"{nombre} no es una fecha valida") from exc
    return texto


def leer_parametros(qs: dict | None) -> dict:
    qs = qs or {}
    p = {}
    for campo in ("device_id", "fog_node_id", "label"):
        if campo in qs:
            if not TEXTO.match(qs[campo] or ""):
                raise ParametroInvalido(f"{campo} invalido")
            p[campo] = qs[campo]
    if "alert" in qs:
        if qs["alert"] != "1":
            raise ParametroInvalido("alert solo admite el valor 1")
        p["alert"] = "1"

    limite = qs.get("limit", str(LIMIT_DEFECTO))
    if not re.fullmatch(r"\d{1,3}", limite or "") or not 1 <= int(limite) <= LIMIT_MAXIMO:
        raise ParametroInvalido(f"limit debe ser un numero entre 1 y {LIMIT_MAXIMO}")
    p["limit"] = int(limite)

    p["desde"] = _fecha("desde", qs["desde"], fin_del_dia=False) if qs.get("desde") else None
    p["hasta"] = _fecha("hasta", qs["hasta"], fin_del_dia=True) if qs.get("hasta") else None
    if p["desde"] and p["hasta"] and p["desde"] > p["hasta"]:
        raise ParametroInvalido("desde no puede ser posterior a hasta")

    p["next"] = qs.get("next") or None
    return p


# ---------- Paginacion ----------
# `next` es un JSON en base64url: {"i": indice, "d": dia por el que se sigue (solo sin filtro), "k": LastEvaluatedKey}.
# Todas las claves de la tabla son texto, asi que LastEvaluatedKey se puede guardar tal cual.


def codificar_next(estado: dict) -> str:
    return base64.urlsafe_b64encode(json.dumps(estado, separators=(",", ":")).encode()).decode().rstrip("=")


def decodificar_next(token: str, indice: str) -> dict:
    try:
        relleno = "=" * (-len(token) % 4)
        estado = json.loads(base64.urlsafe_b64decode(token + relleno))
    except (ValueError, binascii.Error) as exc:
        raise ParametroInvalido("next invalido") from exc
    if not isinstance(estado, dict) or estado.get("i") != indice:
        raise ParametroInvalido("next no corresponde a estos filtros")
    k = estado.get("k")
    if k is not None and (not isinstance(k, dict) or not all(isinstance(v, str) for v in k.values())):
        raise ParametroInvalido("next invalido")
    if "d" in estado and not (isinstance(estado["d"], str) and FECHA.match(estado["d"])):
        raise ParametroInvalido("next invalido")
    return estado


# ---------- GET /events ----------


def _rango(clave, desde: str | None, hasta: str | None):
    """Condicion sobre `timestamp` (clave de orden de la tabla y de todos los GSI)."""
    ts = Key("timestamp")
    if desde and hasta:
        return clave & ts.between(desde, hasta)
    if desde:
        return clave & ts.gte(desde)
    if hasta:
        return clave & ts.lte(hasta)
    return clave


def plan_de_consulta(p: dict) -> tuple[str, str | None, str | None, object]:
    """Devuelve (nombre del indice para `next`, IndexName, atributo de la clave, filtro adicional)."""
    principal = next(((campo, idx) for campo, idx in FILTROS_INDICE if campo in p), None)
    filtro = None
    for campo, _ in FILTROS_INDICE:
        if campo in p and (principal is None or campo != principal[0]):
            condicion = Attr(campo).eq(p[campo])
            filtro = condicion if filtro is None else filtro & condicion
    if principal is None:
        return INDICE_DIA, INDICE_DIA, "dia", filtro
    campo, idx = principal
    return idx or "tabla", idx, campo, filtro


def dias_a_consultar(desde: str | None, hasta: str | None, ahora: datetime) -> list[str]:
    """Dias (YYYY-MM-DD) del mas nuevo al mas viejo. Sin `desde`: el dia final y el anterior (hoy y ayer)."""
    fin = datetime.strptime(hasta[:10], "%Y-%m-%d") if hasta else ahora.replace(tzinfo=None)
    fin = min(fin, ahora.replace(tzinfo=None))
    inicio = datetime.strptime(desde[:10], "%Y-%m-%d") if desde else fin - timedelta(days=1)
    inicio = max(inicio, fin - timedelta(days=DIAS_MAXIMOS - 1))
    dias = []
    dia = fin
    while dia.date() >= inicio.date():
        dias.append(dia.strftime("%Y-%m-%d"))
        dia -= timedelta(days=1)
    return dias


def _con_foto(item: dict) -> dict:
    if item.get("s3_key"):
        item["foto_url"] = _s3().generate_presigned_url(
            "get_object",
            Params={"Bucket": os.environ["BUCKET_SNAPSHOTS"], "Key": item["s3_key"]},
            ExpiresIn=SEGUNDOS_FOTO_URL,
        )
    return item


def consultar_eventos(p: dict, ahora: datetime) -> dict:
    tabla = _dynamodb().Table(os.environ["TABLA_EVENTOS"])
    nombre, indice, campo, filtro = plan_de_consulta(p)
    estado = decodificar_next(p["next"], nombre) if p["next"] else {"i": nombre}

    if campo == "dia":
        claves = dias_a_consultar(p["desde"], p["hasta"], ahora)
        # El dia va en el token y no su posicion: si entre dos paginas cambia la fecha, no se salta nada.
        if "d" in estado:
            claves = [d for d in claves if d <= estado["d"]]
            if not claves or claves[0] != estado["d"]:
                estado["k"] = None  # ese dia ya no esta en el rango: se empieza el siguiente desde el principio
    else:
        claves = [p[campo]]

    items: list[dict] = []
    pos = 0
    inicio = estado.get("k")
    llamadas = 0
    while pos < len(claves) and len(items) < p["limit"] and llamadas < CONSULTAS_MAXIMAS:
        args = {
            "KeyConditionExpression": _rango(Key(campo).eq(claves[pos]), p["desde"], p["hasta"]),
            "ScanIndexForward": False,  # del mas nuevo al mas viejo
            "Limit": p["limit"] - len(items),
        }
        if indice:
            args["IndexName"] = indice
        if filtro is not None:
            args["FilterExpression"] = filtro
        if inicio:
            args["ExclusiveStartKey"] = inicio
        r = tabla.query(**args)
        llamadas += 1
        items.extend(r.get("Items", []))
        inicio = r.get("LastEvaluatedKey")
        if not inicio:
            pos += 1  # este dia (o esta clave) se termino: sigue el siguiente

    siguiente = None
    if pos < len(claves):
        siguiente = {"i": nombre, "k": inicio}
        if campo == "dia":
            siguiente["d"] = claves[pos]
    return {
        "count": len(items),
        "items": [_con_foto(i) for i in items],
        "next": codificar_next(siguiente) if siguiente else None,
    }


# ---------- GET /nodes ----------


def consultar_nodos(ahora: datetime) -> dict:
    tabla = _dynamodb().Table(os.environ["TABLA_NODOS"])
    filas, args = [], {}
    while True:
        r = tabla.scan(**args)
        filas.extend(r.get("Items", []))
        if "LastEvaluatedKey" not in r:
            break
        args["ExclusiveStartKey"] = r["LastEvaluatedKey"]

    nodos = []
    for fila in sorted(filas, key=lambda f: f["fog_node_id"]):
        ultimo = fila.get("ultimo_latido")
        en_linea = False
        if ultimo:
            try:
                visto = datetime.strptime(ultimo, "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=UTC)
                en_linea = (ahora - visto).total_seconds() < SEGUNDOS_EN_LINEA
            except ValueError:
                log.warning("ultimo_latido con formato invalido: %s", fila)
        nodos.append(
            {
                "fog_node_id": fila["fog_node_id"],
                "en_linea": en_linea,
                "ultimo_latido": ultimo,
                "metrics": fila.get("metrics", {}),
            }
        )
    return {"items": nodos}


# ---------- Handler ----------


def handler(event, _context):
    ruta = event.get("resource") or event.get("path")
    metodo = event.get("httpMethod")
    ahora = datetime.fromtimestamp(time.time(), UTC)
    try:
        if metodo == "GET" and ruta == "/events":
            return respuesta(200, consultar_eventos(leer_parametros(event.get("queryStringParameters")), ahora))
        if metodo == "GET" and ruta == "/nodes":
            return respuesta(200, consultar_nodos(ahora))
        return respuesta(404, {"error": f"ruta desconocida: {metodo} {ruta}"})
    except ParametroInvalido as exc:
        return respuesta(400, {"error": "parametros invalidos", "detalle": str(exc)})
    except Exception:
        log.exception("error en %s %s", metodo, ruta)
        return respuesta(500, {"error": "error interno"})
