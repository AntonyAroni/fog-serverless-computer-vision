"""Tests de la Lambda consultas (GET /events y GET /nodes) con moto: no usan AWS real."""

import json
from datetime import UTC, datetime
from urllib.parse import parse_qs, urlparse

import pytest
import requests

from consultas import app

# "Ahora" fijo para los tests: 2026-12-03 15:00 UTC.
AHORA = datetime(2026, 12, 3, 15, 0, 0, tzinfo=UTC)


@pytest.fixture
def aws(nube, monkeypatch):
    app._dynamodb.cache_clear()
    app._s3.cache_clear()
    monkeypatch.setattr(app.time, "time", AHORA.timestamp)
    return nube


def guardar(aws, timestamp, device_id="cam-01", label="person", fog_node_id="fog-01", **extra):
    """Guarda un evento como lo deja procesar_eventos (con `dia`)."""
    item = {
        "device_id": device_id,
        "fog_node_id": fog_node_id,
        "timestamp": timestamp,
        "event_type": "new_detection",
        "label": label,
        "dia": timestamp[:10],
        **extra,
    }
    aws["eventos"].put_item(Item=item)
    return item


def get(ruta="/events", **qs):
    evento = {"resource": ruta, "path": ruta, "httpMethod": "GET", "queryStringParameters": qs or None}
    r = app.handler(evento, None)
    return r["statusCode"], json.loads(r["body"]), r["headers"]


def timestamps(cuerpo):
    return [i["timestamp"] for i in cuerpo["items"]]


# ---------- Filtros e indices ----------


def test_label_devuelve_del_mas_nuevo_al_mas_viejo(aws):
    guardar(aws, "2026-12-01T10:00:00.000Z")
    guardar(aws, "2026-12-03T10:00:00.000Z", device_id="cam-02")
    guardar(aws, "2026-12-02T10:00:00.000Z")
    guardar(aws, "2026-12-03T11:00:00.000Z", label="car")

    codigo, cuerpo, _ = get(label="person")

    assert codigo == 200
    assert timestamps(cuerpo) == ["2026-12-03T10:00:00.000Z", "2026-12-02T10:00:00.000Z", "2026-12-01T10:00:00.000Z"]
    assert cuerpo["count"] == 3
    assert cuerpo["next"] is None


def test_device_id_usa_la_tabla_y_aplica_los_demas_filtros(aws):
    guardar(aws, "2026-12-03T10:00:00.000Z", label="person")
    guardar(aws, "2026-12-03T10:00:01.000Z", label="car")
    guardar(aws, "2026-12-03T10:00:02.000Z", label="person", device_id="otra")

    _, cuerpo, _ = get(device_id="cam-01", label="person")

    assert [(i["device_id"], i["label"]) for i in cuerpo["items"]] == [("cam-01", "person")]


def test_fog_node_id(aws):
    guardar(aws, "2026-12-03T10:00:00.000Z", fog_node_id="fog-01")
    guardar(aws, "2026-12-03T10:00:01.000Z", fog_node_id="fog-02")

    _, cuerpo, _ = get(fog_node_id="fog-02")

    assert timestamps(cuerpo) == ["2026-12-03T10:00:01.000Z"]


def test_alert_solo_devuelve_las_alertas(aws):
    guardar(aws, "2026-12-03T04:30:00.000Z", alert="1", alert_rule="persona-de-noche")
    guardar(aws, "2026-12-03T10:00:00.000Z")

    _, cuerpo, _ = get(alert="1")

    assert timestamps(cuerpo) == ["2026-12-03T04:30:00.000Z"]
    assert cuerpo["items"][0]["alert_rule"] == "persona-de-noche"


def test_sin_filtro_devuelve_hoy_y_ayer(aws):
    guardar(aws, "2026-12-03T09:00:00.000Z")  # hoy
    guardar(aws, "2026-12-02T23:00:00.000Z", device_id="cam-02")  # ayer
    guardar(aws, "2026-12-01T12:00:00.000Z")  # antes de ayer: no sale

    _, cuerpo, _ = get()

    assert timestamps(cuerpo) == ["2026-12-03T09:00:00.000Z", "2026-12-02T23:00:00.000Z"]


def test_sin_filtro_con_desde_recorre_los_dias_del_rango(aws):
    guardar(aws, "2026-12-03T09:00:00.000Z")
    guardar(aws, "2026-11-30T12:00:00.000Z")
    guardar(aws, "2026-11-28T12:00:00.000Z")  # antes de `desde`

    _, cuerpo, _ = get(desde="2026-11-29")

    assert timestamps(cuerpo) == ["2026-12-03T09:00:00.000Z", "2026-11-30T12:00:00.000Z"]


@pytest.mark.parametrize(
    ("desde", "hasta", "esperados"),
    [
        ("2026-12-02", None, ["2026-12-03T10:00:00.000Z", "2026-12-02T10:00:00.000Z"]),
        (None, "2026-12-02", ["2026-12-02T10:00:00.000Z", "2026-12-01T10:00:00.000Z"]),
        ("2026-12-02T00:00:00Z", "2026-12-02T23:59:59Z", ["2026-12-02T10:00:00.000Z"]),
        ("2026-12-02T10:00:00.000Z", "2026-12-02T10:00:00.000Z", ["2026-12-02T10:00:00.000Z"]),
    ],
)
def test_desde_y_hasta(aws, desde, hasta, esperados):
    for ts in ("2026-12-01T10:00:00.000Z", "2026-12-02T10:00:00.000Z", "2026-12-03T10:00:00.000Z"):
        guardar(aws, ts)
    qs = {k: v for k, v in {"desde": desde, "hasta": hasta}.items() if v}

    _, cuerpo, _ = get(label="person", **qs)

    assert timestamps(cuerpo) == esperados


def test_nunca_hace_scan_sobre_la_tabla_de_eventos(aws, monkeypatch):
    guardar(aws, "2026-12-03T10:00:00.000Z")
    tabla_real = app._dynamodb().Table

    class SinScan:
        def __init__(self, nombre):
            self._tabla = tabla_real(nombre)

        def scan(self, **_):
            raise AssertionError("Scan sobre la tabla de eventos")

        def __getattr__(self, nombre):
            return getattr(self._tabla, nombre)

    monkeypatch.setattr(app._dynamodb(), "Table", SinScan)
    for qs in ({}, {"label": "person"}, {"device_id": "cam-01"}, {"fog_node_id": "fog-01"}, {"alert": "1"}):
        codigo, _, _ = get(**qs)
        assert codigo == 200


# ---------- Paginacion ----------


@pytest.mark.parametrize("filtro", [{"label": "person"}, {}, {"device_id": "cam-01", "label": "person"}])
def test_paginacion_con_next_recorre_todo_sin_repetir(aws, filtro):
    esperados = []
    for dia in ("2026-12-02", "2026-12-03"):
        for minuto in range(4):
            esperados.append(guardar(aws, f"{dia}T10:0{minuto}:00.000Z")["timestamp"])
        guardar(aws, f"{dia}T11:00:00.000Z", label="car")  # lo descarta el filtro (si lo hay)
    esperados.sort(reverse=True)

    vistos, token, paginas = [], None, 0
    while True:
        qs = dict(filtro, limit="3", **({"next": token} if token else {}))
        codigo, cuerpo, _ = get(**qs)
        assert codigo == 200
        assert cuerpo["count"] <= 3
        vistos += [i["timestamp"] for i in cuerpo["items"] if i["label"] == "person"]
        token = cuerpo["next"]
        paginas += 1
        if not token:
            break
        assert paginas < 20

    assert vistos == esperados


def test_next_de_otro_filtro_recibe_400(aws):
    for minuto in range(3):
        guardar(aws, f"2026-12-03T10:0{minuto}:00.000Z")
    _, cuerpo, _ = get(label="person", limit="1")
    assert cuerpo["next"]

    codigo, _, _ = get(device_id="cam-01", next=cuerpo["next"])
    assert codigo == 400


# ---------- Fotos ----------


def test_evento_con_s3_key_trae_foto_url_de_5_minutos(aws):
    clave = "snapshots/cam-01/2026-12-03T10-00-00-000Z.jpg"
    aws["s3"].put_object(Bucket="fogcv-test-snapshots", Key=clave, Body=b"\xff\xd8foto", ContentType="image/jpeg")
    guardar(aws, "2026-12-03T10:00:00.000Z", s3_key=clave)
    guardar(aws, "2026-12-03T10:00:01.000Z")

    _, cuerpo, _ = get(label="person")
    sin_foto, con_foto = cuerpo["items"]

    assert "foto_url" not in sin_foto
    url = urlparse(con_foto["foto_url"])
    assert url.path.endswith(clave)
    assert parse_qs(url.query)["X-Amz-Expires"] == ["300"]
    assert requests.get(con_foto["foto_url"], timeout=5).content == b"\xff\xd8foto"


def test_numeros_salen_como_json(aws):
    from decimal import Decimal

    guardar(aws, "2026-12-03T10:00:00.000Z", confidence=Decimal("0.91"), count=Decimal("2"))
    _, cuerpo, _ = get(label="person")
    assert cuerpo["items"][0]["confidence"] == 0.91
    assert cuerpo["items"][0]["count"] == 2


# ---------- Parametros invalidos ----------


@pytest.mark.parametrize(
    "qs",
    [
        {"limit": "abc"},
        {"limit": "0"},
        {"limit": "101"},
        {"limit": "-5"},
        {"limit": "1.5"},
        {"desde": "ayer"},
        {"desde": "2026-12-02 10:00:00"},
        {"desde": "2026-13-01"},
        {"hasta": "2026-12-02T25:00:00Z"},
        {"desde": "2026-12-03", "hasta": "2026-12-01"},
        {"alert": "0"},
        {"label": ""},
        {"device_id": "a" * 65},
        {"next": "no-es-un-token!!"},
        {"next": "e30"},  # base64 de "{}": no corresponde al indice
    ],
)
def test_parametros_invalidos_reciben_400_con_cors(aws, qs):
    codigo, cuerpo, cabeceras = get(**qs)
    assert codigo == 400
    assert cuerpo["error"] == "parametros invalidos"
    assert cabeceras["Access-Control-Allow-Origin"] == "*"


def test_respuesta_200_trae_cabeceras_cors(aws):
    _, _, cabeceras = get()
    assert cabeceras["Access-Control-Allow-Origin"] == "*"
    assert "x-api-key" in cabeceras["Access-Control-Allow-Headers"]


def test_ruta_desconocida_404(aws):
    codigo, _, _ = get("/otra")
    assert codigo == 404


# ---------- GET /nodes ----------


def test_nodes_marca_en_linea_segun_el_ultimo_latido(aws):
    aws["nodos"].put_item(
        Item={"fog_node_id": "fog-02", "ultimo_latido": "2026-12-03T14:59:00.000Z", "metrics": {"fps": 3}}
    )  # hace 60 s
    aws["nodos"].put_item(
        Item={"fog_node_id": "fog-01", "ultimo_latido": "2026-12-03T14:58:00.000Z", "metrics": {"fps": 1}}
    )  # hace 120 s

    codigo, cuerpo, cabeceras = get("/nodes")

    assert codigo == 200
    assert cabeceras["Access-Control-Allow-Origin"] == "*"
    assert cuerpo == {
        "items": [
            {"fog_node_id": "fog-01", "en_linea": False, "ultimo_latido": "2026-12-03T14:58:00.000Z",
             "metrics": {"fps": 1}},
            {"fog_node_id": "fog-02", "en_linea": True, "ultimo_latido": "2026-12-03T14:59:00.000Z",
             "metrics": {"fps": 3}},
        ]
    }


def test_nodes_vacio(aws):
    codigo, cuerpo, _ = get("/nodes")
    assert (codigo, cuerpo) == (200, {"items": []})
