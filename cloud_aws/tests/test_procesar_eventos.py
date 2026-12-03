"""Tests de procesar_eventos con moto: no usan AWS real."""

import json
import time

import boto3
import pytest
from moto import mock_aws

from procesar_eventos import app

REGION = "us-east-1"


def mensaje(evento, message_id="m1"):
    return {"messageId": message_id, "body": json.dumps(evento)}


def evento_base(**cambios):
    evento = {
        "device_id": "cam-aqp-01",
        "fog_node_id": "fog-01",
        "timestamp": "2026-12-02T15:15:03.120Z",  # 10:15 en Peru: fuera de la regla nocturna
        "event_type": "new_detection",
        "label": "person",
        "confidence": 0.91,
        "count": 1,
        "bbox": [112.0, 40.5, 388.2, 470.0],
        "counts": {"person": 1},
    }
    evento.update(cambios)
    return evento


@pytest.fixture
def aws(monkeypatch):
    monkeypatch.setenv("AWS_DEFAULT_REGION", REGION)
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "test")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "test")
    with mock_aws():
        app._dynamodb.cache_clear()
        app._sns.cache_clear()
        ddb = boto3.resource("dynamodb", region_name=REGION)
        eventos = ddb.create_table(
            TableName="fogcv-test-eventos",
            BillingMode="PAY_PER_REQUEST",
            AttributeDefinitions=[
                {"AttributeName": "device_id", "AttributeType": "S"},
                {"AttributeName": "timestamp", "AttributeType": "S"},
            ],
            KeySchema=[
                {"AttributeName": "device_id", "KeyType": "HASH"},
                {"AttributeName": "timestamp", "KeyType": "RANGE"},
            ],
        )
        nodos = ddb.create_table(
            TableName="fogcv-test-nodos",
            BillingMode="PAY_PER_REQUEST",
            AttributeDefinitions=[{"AttributeName": "fog_node_id", "AttributeType": "S"}],
            KeySchema=[{"AttributeName": "fog_node_id", "KeyType": "HASH"}],
        )
        sns = boto3.client("sns", region_name=REGION)
        tema = sns.create_topic(Name="fogcv-test-alertas")["TopicArn"]
        # Una cola suscrita al tema para poder leer lo que se publico.
        sqs = boto3.client("sqs", region_name=REGION)
        cola_url = sqs.create_queue(QueueName="fogcv-test-espia")["QueueUrl"]
        cola_arn = sqs.get_queue_attributes(QueueUrl=cola_url, AttributeNames=["QueueArn"])["Attributes"]["QueueArn"]
        sns.subscribe(TopicArn=tema, Protocol="sqs", Endpoint=cola_arn)

        monkeypatch.setenv("TABLA_EVENTOS", "fogcv-test-eventos")
        monkeypatch.setenv("TABLA_NODOS", "fogcv-test-nodos")
        monkeypatch.setenv("TEMA_ALERTAS", tema)
        monkeypatch.setenv("DIAS_RETENCION", "30")

        def alertas():
            r = sqs.receive_message(QueueUrl=cola_url, MaxNumberOfMessages=10)
            return [json.loads(m["Body"]) for m in r.get("Messages", [])]

        yield {"eventos": eventos, "nodos": nodos, "alertas": alertas}


def test_evento_valido_se_guarda_con_ttl_y_dia(aws):
    antes = int(time.time())
    r = app.handler({"Records": [mensaje(evento_base())]}, None)

    assert r == {"batchItemFailures": []}
    item = aws["eventos"].get_item(Key={"device_id": "cam-aqp-01", "timestamp": "2026-12-02T15:15:03.120Z"})["Item"]
    assert item["dia"] == "2026-12-02"
    assert antes + 30 * 86400 <= item["expires_at"] <= int(time.time()) + 30 * 86400
    assert item["label"] == "person"
    assert "alert" not in item
    assert aws["alertas"]() == []


def test_regla_nocturna_marca_alerta_y_publica_en_sns(aws):
    # 04:30 UTC = 23:30 en Peru, dentro de 22:00-06:00
    evento = evento_base(timestamp="2026-12-03T04:30:00.000Z")
    r = app.handler({"Records": [mensaje(evento)]}, None)

    assert r == {"batchItemFailures": []}
    item = aws["eventos"].get_item(Key={"device_id": "cam-aqp-01", "timestamp": "2026-12-03T04:30:00.000Z"})["Item"]
    assert item["alert"] == "1"
    assert item["alert_rule"] == "persona-de-noche"
    publicadas = aws["alertas"]()
    assert len(publicadas) == 1
    assert publicadas[0]["Subject"] == "fogcv alerta: persona-de-noche"
    assert "Hora (Peru): 2026-12-02 23:30:00" in publicadas[0]["Message"]


@pytest.mark.parametrize(
    "cambios",
    [
        {"timestamp": "2026-12-02T15:00:00.000Z"},  # 10:00 en Peru: de dia
        {"timestamp": "2026-12-03T04:30:00.000Z", "label": "car"},  # otra clase
        {"timestamp": "2026-12-03T04:30:00.000Z", "confidence": 0.3},  # poca confianza
        {"timestamp": "2026-12-03T04:30:00.000Z", "event_type": "heartbeat"},  # tipo que la regla no mira
        {"timestamp": "2026-12-03T11:00:00.000Z"},  # 06:00 en Peru: la franja ya termino
    ],
)
def test_regla_no_dispara(aws, cambios):
    r = app.handler({"Records": [mensaje(evento_base(**cambios))]}, None)
    assert r == {"batchItemFailures": []}
    assert aws["alertas"]() == []


def test_campos_de_la_nube_que_manda_el_cliente_se_descartan(aws):
    evento = evento_base(alert="1", alert_rule="falsa", expires_at=1)
    app.handler({"Records": [mensaje(evento)]}, None)
    item = aws["eventos"].get_item(Key={"device_id": "cam-aqp-01", "timestamp": evento["timestamp"]})["Item"]
    assert "alert" not in item
    assert "alert_rule" not in item
    assert item["expires_at"] > 1


@pytest.mark.parametrize(
    "cuerpo",
    [
        json.dumps(evento_base(device_id="")),
        json.dumps(evento_base(event_type="otro")),
        json.dumps(evento_base(timestamp="2026-12-02 15:15:03")),
        json.dumps(evento_base(timestamp="2026-13-02T15:15:03.120Z")),
        json.dumps([1, 2, 3]),
        "esto no es json",
    ],
)
def test_mensaje_invalido_vuelve_a_la_cola(aws, cuerpo):
    r = app.handler({"Records": [{"messageId": "malo", "body": cuerpo}]}, None)
    assert r == {"batchItemFailures": [{"itemIdentifier": "malo"}]}
    assert aws["eventos"].scan()["Count"] == 0


def test_lote_mixto_solo_reporta_los_que_fallan(aws):
    lote = [
        mensaje(evento_base(), "ok-1"),
        {"messageId": "malo", "body": "{}"},
        mensaje(evento_base(timestamp="2026-12-02T15:15:04.000Z"), "ok-2"),
    ]
    r = app.handler({"Records": lote}, None)
    assert r == {"batchItemFailures": [{"itemIdentifier": "malo"}]}
    assert aws["eventos"].scan()["Count"] == 2


def test_latido_va_a_la_tabla_de_nodos(aws):
    latido = {
        "device_id": "fog-01",
        "fog_node_id": "fog-01",
        "timestamp": "2026-12-02T21:15:30.000Z",
        "event_type": "node_heartbeat",
        "label": "none",
        "metrics": {"fps": 3.1, "pendientes": 0, "latencia_media_ms": 34.2},
    }
    r = app.handler({"Records": [mensaje(latido)]}, None)

    assert r == {"batchItemFailures": []}
    nodo = aws["nodos"].get_item(Key={"fog_node_id": "fog-01"})["Item"]
    assert nodo["ultimo_latido"] == "2026-12-02T21:15:30.000Z"
    assert float(nodo["metrics"]["fps"]) == 3.1
    assert aws["eventos"].scan()["Count"] == 0


def test_latido_viejo_no_pisa_al_nuevo(aws):
    nuevo = {
        "device_id": "fog-01",
        "fog_node_id": "fog-01",
        "timestamp": "2026-12-02T21:16:00.000Z",
        "event_type": "node_heartbeat",
        "label": "none",
        "metrics": {"fps": 5},
    }
    viejo = dict(nuevo, timestamp="2026-12-02T21:15:30.000Z", metrics={"fps": 1})
    r = app.handler({"Records": [mensaje(nuevo, "a"), mensaje(viejo, "b")]}, None)

    assert r == {"batchItemFailures": []}
    nodo = aws["nodos"].get_item(Key={"fog_node_id": "fog-01"})["Item"]
    assert nodo["ultimo_latido"] == "2026-12-02T21:16:00.000Z"
    assert nodo["metrics"]["fps"] == 5


def test_reintento_del_mismo_evento_no_duplica(aws):
    evento = evento_base()
    app.handler({"Records": [mensaje(evento, "a")]}, None)
    app.handler({"Records": [mensaje(evento, "b")]}, None)
    assert aws["eventos"].scan()["Count"] == 1


def test_ejemplos_de_docs_cumplen_el_contrato(aws):
    """Los ejemplos de docs/ejemplos/ deben pasar la validacion de la Lambda."""
    from pathlib import Path

    raiz = Path(__file__).resolve().parents[2]
    for nombre in ("evento.json", "latido_nodo.json"):
        evento = json.loads((raiz / "docs" / "ejemplos" / nombre).read_text(encoding="utf-8"))
        app.validar(evento)
