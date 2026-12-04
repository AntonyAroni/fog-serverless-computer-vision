"""YOLOv8n en ONNX sin ultralytics ni torch: el mismo pre y posproceso que usa el fog.

El fog corre `YOLO(...).predict()` de ultralytics. Aqui se replica paso a paso, con numpy y OpenCV,
para que la imagen de la Lambda pese poco y arranque rapido:

1. letterbox a 640x640 (relleno gris 114, centrado), BGR -> RGB, 0..1;
2. salida (1, 84, 8400): 4 coordenadas xywh + 80 puntajes de clase por cada caja candidata;
3. umbral de confianza, NMS por clase (IoU 0.7, hasta 300 cajas) y cajas de vuelta al tamano original.

Los valores por defecto (conf 0.25, iou 0.7, max_det 300) son los de ultralytics, igual que en el fog.
"""

import time

import cv2
import numpy as np

TAMANO = 640
RELLENO = 114
MAX_WH = 7680  # desplazamiento por clase para hacer NMS de todas las clases de una vez (como ultralytics)
MAX_NMS = 30000

# Clases de COCO en el orden del modelo (las mismas que `model.names` en el fog).
CLASES = (
    "person", "bicycle", "car", "motorcycle", "airplane", "bus", "train", "truck", "boat", "traffic light",
    "fire hydrant", "stop sign", "parking meter", "bench", "bird", "cat", "dog", "horse", "sheep", "cow",
    "elephant", "bear", "zebra", "giraffe", "backpack", "umbrella", "handbag", "tie", "suitcase", "frisbee",
    "skis", "snowboard", "sports ball", "kite", "baseball bat", "baseball glove", "skateboard", "surfboard",
    "tennis racket", "bottle", "wine glass", "cup", "fork", "knife", "spoon", "bowl", "banana", "apple",
    "sandwich", "orange", "broccoli", "carrot", "hot dog", "pizza", "donut", "cake", "chair", "couch",
    "potted plant", "bed", "dining table", "toilet", "tv", "laptop", "mouse", "remote", "keyboard",
    "cell phone", "microwave", "oven", "toaster", "sink", "refrigerator", "book", "clock", "vase",
    "scissors", "teddy bear", "hair drier", "toothbrush",
)


def decodificar_jpeg(datos: bytes) -> np.ndarray:
    """JPEG (o PNG) -> imagen BGR, como `cv2.imdecode` en el fog. ValueError si no es una imagen."""
    if not datos:
        raise ValueError("La imagen esta vacia")
    imagen = cv2.imdecode(np.frombuffer(datos, dtype=np.uint8), cv2.IMREAD_COLOR)
    if imagen is None:
        raise ValueError("No se pudo decodificar la imagen (se espera un JPEG)")
    return imagen


def letterbox(imagen: np.ndarray, tamano: int = TAMANO) -> tuple[np.ndarray, float, tuple[int, int]]:
    """Escala sin deformar y rellena hasta tamano x tamano. Devuelve la imagen, la escala y el relleno (x, y)."""
    alto, ancho = imagen.shape[:2]
    escala = min(tamano / alto, tamano / ancho)
    nuevo_ancho, nuevo_alto = round(ancho * escala), round(alto * escala)
    dw, dh = (tamano - nuevo_ancho) / 2, (tamano - nuevo_alto) / 2
    if (ancho, alto) != (nuevo_ancho, nuevo_alto):
        imagen = cv2.resize(imagen, (nuevo_ancho, nuevo_alto), interpolation=cv2.INTER_LINEAR)
    arriba, abajo = round(dh - 0.1), round(dh + 0.1)
    izquierda, derecha = round(dw - 0.1), round(dw + 0.1)
    imagen = cv2.copyMakeBorder(
        imagen, arriba, abajo, izquierda, derecha, cv2.BORDER_CONSTANT, value=(RELLENO, RELLENO, RELLENO)
    )
    return imagen, escala, (izquierda, arriba)


def preparar(imagen: np.ndarray, tamano: int = TAMANO) -> tuple[np.ndarray, float, tuple[int, int]]:
    """Imagen BGR -> tensor (1, 3, tamano, tamano) float32 en RGB 0..1."""
    caja, escala, relleno = letterbox(imagen, tamano)
    tensor = caja[..., ::-1].transpose(2, 0, 1)  # BGR -> RGB, HWC -> CHW
    tensor = np.ascontiguousarray(tensor, dtype=np.float32) / 255.0
    return tensor[None], escala, relleno


def nms(cajas: np.ndarray, puntajes: np.ndarray, iou: float) -> np.ndarray:
    """NMS voraz (igual que torchvision.ops.nms). Devuelve los indices conservados, de mayor a menor puntaje."""
    x1, y1, x2, y2 = cajas.T
    areas = (x2 - x1) * (y2 - y1)
    orden = puntajes.argsort()[::-1]
    conservar = []
    while orden.size:
        i = orden[0]
        conservar.append(i)
        resto = orden[1:]
        ancho = np.maximum(0.0, np.minimum(x2[i], x2[resto]) - np.maximum(x1[i], x1[resto]))
        alto = np.maximum(0.0, np.minimum(y2[i], y2[resto]) - np.maximum(y1[i], y1[resto]))
        interseccion = ancho * alto
        solape = interseccion / (areas[i] + areas[resto] - interseccion + 1e-9)
        orden = resto[solape <= iou]
    return np.array(conservar, dtype=np.int64)


def posprocesar(
    salida: np.ndarray,
    escala: float,
    relleno: tuple[int, int],
    forma_original: tuple[int, int],
    conf: float = 0.25,
    iou: float = 0.7,
    max_det: int = 300,
) -> list[dict]:
    """Salida cruda (1, 4 + clases, N) -> lista de detecciones con el formato del fog."""
    pred = np.asarray(salida, dtype=np.float32)[0].T  # (N, 4 + clases)
    puntajes_clase = pred[:, 4:]
    clase = puntajes_clase.argmax(axis=1)
    confianza = puntajes_clase[np.arange(len(pred)), clase]
    filtro = confianza > conf
    if not filtro.any():
        return []
    pred, clase, confianza = pred[filtro], clase[filtro], confianza[filtro]

    orden = confianza.argsort()[::-1][:MAX_NMS]
    pred, clase, confianza = pred[orden], clase[orden], confianza[orden]

    xc, yc, w, h = pred[:, 0], pred[:, 1], pred[:, 2], pred[:, 3]
    cajas = np.stack([xc - w / 2, yc - h / 2, xc + w / 2, yc + h / 2], axis=1)
    conservar = nms(cajas + clase[:, None] * MAX_WH, confianza, iou)[:max_det]
    cajas, clase, confianza = cajas[conservar], clase[conservar], confianza[conservar]

    # De vuelta a pixeles de la imagen original, recortando al borde.
    alto, ancho = forma_original
    cajas[:, [0, 2]] = ((cajas[:, [0, 2]] - relleno[0]) / escala).clip(0, ancho)
    cajas[:, [1, 3]] = ((cajas[:, [1, 3]] - relleno[1]) / escala).clip(0, alto)

    return [
        {
            "label": CLASES[c] if c < len(CLASES) else str(c),
            "confidence": round(float(p), 4),
            "bbox": [round(float(v), 1) for v in caja],
        }
        for caja, c, p in zip(cajas, clase.tolist(), confianza, strict=True)
    ]


class DetectorOnnx:
    """Carga el modelo una vez por contenedor y detecta sobre bytes JPEG."""

    def __init__(self, ruta_modelo: str, conf: float = 0.25, iou: float = 0.7):
        import onnxruntime as ort  # solo existe en la imagen de la Lambda

        opciones = ort.SessionOptions()
        opciones.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        self.sesion = ort.InferenceSession(ruta_modelo, sess_options=opciones, providers=["CPUExecutionProvider"])
        self.entrada = self.sesion.get_inputs()[0].name
        self.conf = conf
        self.iou = iou
        # Precalentamiento: la primera corrida reserva memoria y no debe contar en la latencia.
        self.sesion.run(None, {self.entrada: np.zeros((1, 3, TAMANO, TAMANO), dtype=np.float32)})

    def detectar(self, datos: bytes) -> tuple[list[dict], float, int, int]:
        """Igual que `YoloDetector.predict_bytes` del fog: (detecciones, latencia_ms, ancho, alto)."""
        imagen = decodificar_jpeg(datos)
        alto, ancho = imagen.shape[:2]
        t0 = time.perf_counter()
        tensor, escala, relleno = preparar(imagen)
        salida = self.sesion.run(None, {self.entrada: tensor})[0]
        detecciones = posprocesar(salida, escala, relleno, (alto, ancho), self.conf, self.iou)
        latencia_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return detecciones, latencia_ms, ancho, alto
