"""Tests de la Lambda inferir_nube (Fase 6), sin AWS ni el modelo real.

El pre y posproceso se prueban con salidas sintéticas. El handler se prueba con un detector falso
que usa la misma decodificación JPEG que el real. La comparación con ultralytics sobre bus.jpg
(mismas clases, confianzas y cajas) está en las notas de la Fase 6 y en infra/probar-fase6.sh.
"""

import base64
import json

import cv2
import numpy as np
import pytest

from inferir_nube import app
from inferir_nube.yolo_onnx import CLASES, decodificar_jpeg, letterbox, nms, posprocesar, preparar


def _jpeg(ancho=320, alto=240) -> bytes:
    ok, datos = cv2.imencode(".jpg", np.full((alto, ancho, 3), 200, dtype=np.uint8))
    assert ok
    return datos.tobytes()


def _salida(cajas_xywh, clases, confianzas, n_clases=80):
    """Arma una salida cruda (1, 4 + clases, N) como la del modelo."""
    pred = np.zeros((len(cajas_xywh), 4 + n_clases), dtype=np.float32)
    for i, (caja, c, p) in enumerate(zip(cajas_xywh, clases, confianzas, strict=True)):
        pred[i, :4] = caja
        pred[i, 4 + c] = p
    return pred.T[None]


# ---------- pre y posproceso ----------


def test_letterbox_vertical_rellena_a_los_lados():
    imagen = np.zeros((1080, 810, 3), dtype=np.uint8)
    caja, escala, relleno = letterbox(imagen)
    assert caja.shape == (640, 640, 3)
    assert escala == pytest.approx(640 / 1080)
    assert relleno == (80, 0)  # 810 * 0.5926 = 480 de ancho: 80 px de relleno a cada lado
    assert (caja[:, :80] == 114).all() and (caja[:, -80:] == 114).all()


def test_preparar_devuelve_tensor_rgb_normalizado():
    imagen = np.zeros((640, 640, 3), dtype=np.uint8)
    imagen[..., 0] = 255  # azul en BGR
    tensor, escala, relleno = preparar(imagen)
    assert tensor.shape == (1, 3, 640, 640) and tensor.dtype == np.float32
    assert escala == 1 and relleno == (0, 0)
    assert tensor[0, 2].max() == 1.0 and tensor[0, 0].max() == 0.0  # el azul queda en el canal 2 (RGB)


def test_nms_quita_la_caja_solapada_y_conserva_la_separada():
    cajas = np.array([[0, 0, 100, 100], [5, 5, 105, 105], [300, 300, 400, 400]], dtype=np.float32)
    puntajes = np.array([0.9, 0.8, 0.7], dtype=np.float32)
    assert nms(cajas, puntajes, iou=0.7).tolist() == [0, 2]


def test_posprocesar_filtra_por_confianza_y_hace_nms_por_clase():
    salida = _salida(
        [(320, 320, 100, 100), (322, 322, 100, 100), (322, 322, 100, 100), (100, 100, 20, 20)],
        [0, 0, 5, 0],  # dos personas solapadas, un bus en el mismo lugar y una persona con poca confianza
        [0.9, 0.8, 0.6, 0.1],
    )
    detecciones = posprocesar(salida, escala=1.0, relleno=(0, 0), forma_original=(640, 640))
    assert [(d["label"], d["confidence"]) for d in detecciones] == [("person", 0.9), ("bus", 0.6)]
    assert detecciones[0]["bbox"] == [270.0, 270.0, 370.0, 370.0]


def test_posprocesar_vuelve_a_las_coordenadas_originales_y_recorta():
    # Imagen original 1080x810 (alto x ancho): escala 640/1080 y 80 px de relleno horizontal.
    escala = 640 / 1080
    salida = _salida([(80 + 50, 320, 120, 100)], [0], [0.95])
    [d] = posprocesar(salida, escala=escala, relleno=(80, 0), forma_original=(1080, 810))
    x1, y1, x2, y2 = d["bbox"]
    assert x1 == 0.0  # -10 px fuera de la imagen: se recorta al borde
    assert x2 == pytest.approx(110 / escala, abs=0.1)
    assert (y1, y2) == (pytest.approx(270 / escala, abs=0.1), pytest.approx(370 / escala, abs=0.1))


def test_posprocesar_sin_detecciones():
    assert posprocesar(_salida([(10, 10, 5, 5)], [0], [0.2]), 1.0, (0, 0), (640, 640)) == []


def test_clases_de_coco():
    assert len(CLASES) == 80 and CLASES[0] == "person" and CLASES[5] == "bus" and CLASES[67] == "cell phone"


def test_decodificar_rechaza_lo_que_no_es_imagen():
    with pytest.raises(ValueError):
        decodificar_jpeg(b"")
    with pytest.raises(ValueError):
        decodificar_jpeg(b"no soy un jpeg")
    assert decodificar_jpeg(_jpeg(64, 48)).shape == (48, 64, 3)


# ---------- handler ----------


class DetectorFalso:
    def detectar(self, datos):
        imagen = decodificar_jpeg(datos)
        alto, ancho = imagen.shape[:2]
        detecciones = [
            {"label": "person", "confidence": 0.9, "bbox": [1.0, 2.0, 3.0, 4.0]},
            {"label": "person", "confidence": 0.8, "bbox": [5.0, 6.0, 7.0, 8.0]},
            {"label": "bus", "confidence": 0.7, "bbox": [0.0, 0.0, 9.0, 9.0]},
        ]
        return detecciones, 12.5, ancho, alto


@pytest.fixture
def lambda_falsa(monkeypatch):
    monkeypatch.setattr(app, "_detector", DetectorFalso())
    monkeypatch.setattr(app, "_arranque_en_frio", True)
    monkeypatch.setattr(app, "_carga_modelo_ms", 321.0)


def _evento(cuerpo: bytes | str, base64_ok=True, parametros=None):
    if base64_ok and isinstance(cuerpo, bytes):
        cuerpo = base64.b64encode(cuerpo).decode()
    return {
        "httpMethod": "POST",
        "path": "/infer",
        "queryStringParameters": parametros,
        "headers": {"Content-Type": "image/jpeg"},
        "body": cuerpo,
        "isBase64Encoded": base64_ok,
    }


def _cuerpo(respuesta):
    return json.loads(respuesta["body"])


def test_responde_como_el_fog(lambda_falsa):
    respuesta = app.handler(_evento(_jpeg(320, 240), parametros={"device_id": "cel-01"}), None)
    assert respuesta["statusCode"] == 200
    assert respuesta["headers"]["Content-Type"] == "application/json"
    cuerpo = _cuerpo(respuesta)
    assert cuerpo["device_id"] == "cel-01"
    assert cuerpo["counts"] == {"person": 2, "bus": 1}
    assert (cuerpo["frame_width"], cuerpo["frame_height"]) == (320, 240)
    assert cuerpo["latency_ms"] == 12.5
    assert len(cuerpo["detections"]) == 3
    assert set(cuerpo["detections"][0]) == {"label", "confidence", "bbox"}


def test_marca_solo_el_primer_pedido_como_arranque_en_frio(lambda_falsa):
    primero = _cuerpo(app.handler(_evento(_jpeg()), None))
    segundo = _cuerpo(app.handler(_evento(_jpeg()), None))
    assert primero["arranque_en_frio"] is True and primero["carga_modelo_ms"] == 321.0
    assert segundo["arranque_en_frio"] is False and "carga_modelo_ms" not in segundo


def test_device_id_por_defecto(lambda_falsa):
    assert _cuerpo(app.handler(_evento(_jpeg()), None))["device_id"] == "edge-android-01"


@pytest.mark.parametrize("device_id", ["con espacio", "x" * 65, "<script>"])
def test_device_id_invalido(lambda_falsa, device_id):
    assert app.handler(_evento(_jpeg(), parametros={"device_id": device_id}), None)["statusCode"] == 400


@pytest.mark.parametrize(
    "evento",
    [
        _evento(b""),  # cuerpo vacío
        _evento(b"no soy un jpeg"),  # base64 válido, pero no es una imagen
        _evento("%%%no-base64%%%", base64_ok=True),  # base64 inválido
        _evento('{"frame": "..."}', base64_ok=False),  # llegó como texto: Content-Type equivocado
    ],
)
def test_cuerpo_invalido_responde_400(lambda_falsa, evento):
    respuesta = app.handler(evento, None)
    assert respuesta["statusCode"] == 400
    assert "error" in _cuerpo(respuesta)


# ---------- plantilla ----------


def test_plantilla_crea_inferir_nube_solo_con_etiqueta():
    """Sin EtiquetaInferirNube, dev se sigue desplegando: todo lo de la Fase 6 depende de la condicion."""
    import yaml
    from test_contrato import RAIZ, _CargadorCfn  # mismo lector de la plantilla que el test del contrato

    plantilla = yaml.load((RAIZ / "infra" / "template.yaml").read_text(encoding="utf-8"), Loader=_CargadorCfn)
    recursos = plantilla["Resources"]
    assert plantilla["Parameters"]["EtiquetaInferirNube"]["Default"] == ""
    for nombre in ("InferirRecurso", "PostInferirMetodo", "InferirNubeLogs", "InferirNubeRol",
                   "InferirNubeFuncion", "InferirNubePermiso"):
        assert recursos[nombre]["Condition"] == "HayInferirNube", nombre
    funcion = recursos["InferirNubeFuncion"]["Properties"]
    assert (funcion["PackageType"], funcion["MemorySize"], funcion["Timeout"]) == ("Image", 2048, 30)
    assert recursos["PostInferirMetodo"]["Properties"]["ApiKeyRequired"] is True
    assert "image/jpeg" in recursos["Api"]["Properties"]["BinaryMediaTypes"]
