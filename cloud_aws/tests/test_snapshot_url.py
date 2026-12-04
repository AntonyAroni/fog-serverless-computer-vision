"""Tests de la Lambda snapshot_url (POST /snapshots/url) con moto: no usan AWS real."""

import json
from urllib.parse import parse_qs, urlparse

import pytest
import requests

from snapshot_url import app

BUCKET = "fogcv-test-snapshots"


@pytest.fixture
def aws(nube):
    app._s3.cache_clear()
    return nube


def post(cuerpo):
    texto = cuerpo if isinstance(cuerpo, str) else json.dumps(cuerpo)
    r = app.handler({"resource": "/snapshots/url", "httpMethod": "POST", "body": texto}, None)
    return r["statusCode"], json.loads(r["body"])


def test_devuelve_url_put_y_s3_key(aws):
    codigo, cuerpo = post({"device_id": "cam-aqp-01", "timestamp": "2026-12-02T21:15:03.120Z"})

    assert codigo == 200
    assert set(cuerpo) == {"url", "s3_key"}
    # Igual que el ejemplo de docs/api.md
    assert cuerpo["s3_key"] == "snapshots/cam-aqp-01/2026-12-02T21-15-03-120Z.jpg"
    url = urlparse(cuerpo["url"])
    assert url.path.endswith(cuerpo["s3_key"])
    consulta = parse_qs(url.query)
    assert consulta["X-Amz-Expires"] == ["300"]
    assert "content-type" in consulta["X-Amz-SignedHeaders"][0]


def test_la_foto_subida_con_la_url_queda_en_el_bucket(aws):
    _, cuerpo = post({"device_id": "cam-01", "timestamp": "2026-12-03T10:00:00.000Z"})

    r = requests.put(cuerpo["url"], data=b"\xff\xd8foto", headers={"Content-Type": "image/jpeg"}, timeout=5)

    assert r.status_code == 200
    objeto = aws["s3"].get_object(Bucket=BUCKET, Key=cuerpo["s3_key"])
    assert objeto["Body"].read() == b"\xff\xd8foto"
    assert objeto["ContentType"] == "image/jpeg"


@pytest.mark.parametrize(
    "cuerpo",
    [
        "esto no es json",
        "[1, 2]",
        "",
        {"timestamp": "2026-12-03T10:00:00.000Z"},
        {"device_id": "cam-01"},
        {"device_id": "../otra", "timestamp": "2026-12-03T10:00:00.000Z"},
        {"device_id": "cam/01", "timestamp": "2026-12-03T10:00:00.000Z"},
        {"device_id": "a" * 65, "timestamp": "2026-12-03T10:00:00.000Z"},
        {"device_id": 5, "timestamp": "2026-12-03T10:00:00.000Z"},
        {"device_id": "cam-01", "timestamp": "2026-12-03 10:00:00"},
        {"device_id": "cam-01", "timestamp": "2026-12-32T10:00:00.000Z"},
    ],
)
def test_peticion_invalida_recibe_400(aws, cuerpo):
    codigo, respuesta = post(cuerpo)
    assert codigo == 400
    assert respuesta["error"] == "peticion invalida"
