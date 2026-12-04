"""El modelo JSON Schema de POST /events (infra/template.yaml) y los ejemplos de docs/ deben coincidir."""

import json
from pathlib import Path

import pytest
import yaml
from jsonschema import Draft4Validator

RAIZ = Path(__file__).resolve().parents[2]


class _CargadorCfn(yaml.SafeLoader):
    """Lee la plantilla de CloudFormation ignorando las etiquetas !Ref, !Sub, etc."""


def _ignorar_etiqueta(loader, _sufijo, nodo):
    if isinstance(nodo, yaml.ScalarNode):
        return loader.construct_scalar(nodo)
    if isinstance(nodo, yaml.SequenceNode):
        return loader.construct_sequence(nodo)
    return loader.construct_mapping(nodo)


_CargadorCfn.add_multi_constructor("!", _ignorar_etiqueta)


def _modelo(recurso):
    plantilla = yaml.load((RAIZ / "infra" / "template.yaml").read_text(encoding="utf-8"), Loader=_CargadorCfn)
    esquema = plantilla["Resources"][recurso]["Properties"]["Schema"]
    Draft4Validator.check_schema(esquema)
    return Draft4Validator(esquema)


@pytest.fixture(scope="module")
def validador():
    return _modelo("EventoModelo")


def _ejemplo(nombre):
    return json.loads((RAIZ / "docs" / "ejemplos" / nombre).read_text(encoding="utf-8"))


@pytest.mark.parametrize("nombre", ["evento.json", "latido_nodo.json"])
def test_ejemplos_de_docs_pasan_el_modelo(validador, nombre):
    assert list(validador.iter_errors(_ejemplo(nombre))) == []


@pytest.mark.parametrize(
    "cambios",
    [
        {"timestamp": "2026-12-02 21:15:03"},  # sin el formato de D7
        {"event_type": "otro"},
        {"confidence": 1.5},
        {"bbox": [1, 2, 3]},
        {"alert": "1"},  # campo que solo pone la nube
    ],
)
def test_modelo_rechaza_eventos_invalidos(validador, cambios):
    evento = _ejemplo("evento.json")
    evento.update(cambios)
    assert list(validador.iter_errors(evento)) != []


@pytest.mark.parametrize("campo", ["device_id", "fog_node_id", "timestamp", "event_type", "label"])
def test_modelo_exige_campos_obligatorios(validador, campo):
    evento = _ejemplo("evento.json")
    del evento[campo]
    assert list(validador.iter_errors(evento)) != []


# ---------- POST /snapshots/url (Fase 3) ----------


@pytest.fixture(scope="module")
def validador_snapshot():
    return _modelo("SnapshotUrlModelo")


def test_modelo_snapshot_acepta_lo_que_acepta_la_lambda(validador_snapshot):
    cuerpo = {"device_id": "cam-aqp-01", "timestamp": "2026-12-02T21:15:03.120Z"}
    assert list(validador_snapshot.iter_errors(cuerpo)) == []


@pytest.mark.parametrize(
    "cuerpo",
    [
        {"device_id": "../otra", "timestamp": "2026-12-02T21:15:03.120Z"},
        {"device_id": "cam/01", "timestamp": "2026-12-02T21:15:03.120Z"},
        {"device_id": "cam-01", "timestamp": "2026-12-02 21:15:03"},
        {"device_id": "cam-01"},
        {"device_id": "cam-01", "timestamp": "2026-12-02T21:15:03.120Z", "extra": 1},
    ],
)
def test_modelo_snapshot_rechaza_cuerpos_invalidos(validador_snapshot, cuerpo):
    assert list(validador_snapshot.iter_errors(cuerpo)) != []
