"""Recursos simulados con moto para los tests de consultas y snapshot_url (no usan AWS real)."""

import boto3
import pytest
from moto import mock_aws

REGION = "us-east-1"
TABLA_EVENTOS = "fogcv-test-eventos"
TABLA_NODOS = "fogcv-test-nodos"
BUCKET = "fogcv-test-snapshots"


def _gsi(nombre, clave):
    return {
        "IndexName": nombre,
        "KeySchema": [
            {"AttributeName": clave, "KeyType": "HASH"},
            {"AttributeName": "timestamp", "KeyType": "RANGE"},
        ],
        "Projection": {"ProjectionType": "ALL"},
    }


@pytest.fixture
def nube(monkeypatch):
    """Tablas con los mismos indices que infra/template.yaml y el bucket de fotos."""
    monkeypatch.setenv("AWS_DEFAULT_REGION", REGION)
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "test")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "test")
    monkeypatch.setenv("TABLA_EVENTOS", TABLA_EVENTOS)
    monkeypatch.setenv("TABLA_NODOS", TABLA_NODOS)
    monkeypatch.setenv("BUCKET_SNAPSHOTS", BUCKET)
    with mock_aws():
        ddb = boto3.resource("dynamodb", region_name=REGION)
        eventos = ddb.create_table(
            TableName=TABLA_EVENTOS,
            BillingMode="PAY_PER_REQUEST",
            AttributeDefinitions=[
                {"AttributeName": a, "AttributeType": "S"}
                for a in ("device_id", "timestamp", "label", "fog_node_id", "alert", "dia")
            ],
            KeySchema=[
                {"AttributeName": "device_id", "KeyType": "HASH"},
                {"AttributeName": "timestamp", "KeyType": "RANGE"},
            ],
            GlobalSecondaryIndexes=[
                _gsi("label-timestamp", "label"),
                _gsi("fog_node_id-timestamp", "fog_node_id"),
                _gsi("alert-timestamp", "alert"),
                _gsi("dia-timestamp", "dia"),
            ],
        )
        nodos = ddb.create_table(
            TableName=TABLA_NODOS,
            BillingMode="PAY_PER_REQUEST",
            AttributeDefinitions=[{"AttributeName": "fog_node_id", "AttributeType": "S"}],
            KeySchema=[{"AttributeName": "fog_node_id", "KeyType": "HASH"}],
        )
        s3 = boto3.client("s3", region_name=REGION)
        s3.create_bucket(Bucket=BUCKET)
        yield {"eventos": eventos, "nodos": nodos, "s3": s3}
