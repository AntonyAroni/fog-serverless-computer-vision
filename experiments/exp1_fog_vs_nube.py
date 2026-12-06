#!/usr/bin/env python3
"""Experimento 1 — Fog vs nube (Fase 9).

Compara tres modos con los mismos frames (los 3 videos de `experiments/videos/` a 5 FPS):

  - `fog`: el fog con su filtro normal. Solo sube eventos.
  - `reenviar_todo`: el mismo fog arrancado con FORWARD_ALL=1. Convierte cada frame en
    un evento y lo sube a la nube.
  - `nube`: el frame completo va a `POST /infer` (Lambda `inferir_nube`).

Para cada modo guarda en `resultados/exp1_fog_vs_nube.csv`:
  frames, invocaciones, bytes_subidos y costo_usd_hora.

  - `invocaciones`: eventos que el fog manda a la nube (fog, reenviar_todo) o frames
    enviados a `POST /infer` (nube). No incluye los latidos del nodo, que son iguales
    en los tres modos.
  - `bytes_subidos`: lo que sale hacia la nube. En el fog sale de `/metrics`
    (`bytes_to_cloud`, antes y después); en la nube es el JPEG de cada frame.
  - `costo_usd_hora`: ESTIMADO. Se escala lo medido a una hora de video a 5 FPS
    (18 000 frames) y se multiplica por los precios públicos de us-east-1 de más abajo.

Modos del fog: arrancar uvicorn normal para `fog`, y con `$env:FORWARD_ALL="1"` para
`reenviar_todo`. Cada vez, reiniciar el fog para empezar los contadores de cero.

Uso (desde la raíz del repo):
    python experiments/exp1_fog_vs_nube.py --modo fog
    python experiments/exp1_fog_vs_nube.py --modo reenviar_todo
    python experiments/exp1_fog_vs_nube.py --modo nube --nube-url https://<api>/dev   # AWS_API_KEY en el entorno
"""

from __future__ import annotations

import argparse
import csv
import os
import statistics
import sys
import time
from argparse import Namespace
from pathlib import Path

import requests

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import correr  # noqa: E402

VIDEOS = ["quieta", "entra_sale", "varias"]
COLUMNAS = ["modo", "frames", "invocaciones", "bytes_subidos", "costo_usd_hora"]
FPS = 5.0
FRAMES_POR_HORA = FPS * 3600

# Precios públicos de AWS en us-east-1 (USD). Son una estimación, no la factura.
API_GW_REST = 3.50 / 1e6  # por petición
SQS_OP = 0.40 / 1e6  # por operación (enviar, recibir y borrar = 3 por mensaje)
LAMBDA_REQ = 0.20 / 1e6  # por invocación
LAMBDA_GB_S = 0.0000166667  # por GB-segundo
DYNAMO_ESCRITURA = 1.25 / 1e6  # por unidad de escritura (eventos < 1 KB)
S3_PUT = 5.00 / 1e6  # por PUT de la foto
# Duración supuesta de las Lambdas de 128 MB (en CloudWatch rondan 20 a 60 ms).
MS_PROCESAR_EVENTOS = 100
MS_SNAPSHOT_URL = 50


def costo_evento() -> float:
    """Costo de un evento con foto: POST /events + SQS + procesar_eventos + DynamoDB + URL de la foto + PUT S3."""
    gb = 128 / 1024
    procesar = LAMBDA_REQ + gb * MS_PROCESAR_EVENTOS / 1000 * LAMBDA_GB_S
    url_foto = LAMBDA_REQ + gb * MS_SNAPSHOT_URL / 1000 * LAMBDA_GB_S
    return API_GW_REST + 3 * SQS_OP + procesar + DYNAMO_ESCRITURA + API_GW_REST + url_foto + S3_PUT


def costo_frame_nube(ms_lambda: float) -> float:
    """Costo de un frame en POST /infer: API Gateway + Lambda de 2048 MB."""
    return API_GW_REST + LAMBDA_REQ + 2.0 * ms_lambda / 1000 * LAMBDA_GB_S


def metricas(url: str) -> dict:
    return requests.get(f"{url.rstrip('/')}/metrics", timeout=10).json()


def esperar_cola(url: str, tope_s: float = 900) -> None:
    """Espera a que el fog termine de subir lo encolado (pendientes = 0)."""
    t0 = time.time()
    while time.time() - t0 < tope_s:
        if metricas(url).get("pendientes", 1) == 0:
            return
        time.sleep(3)
    print("aviso: la cola no se vació a tiempo; los bytes pueden estar incompletos.")


def enviar_videos(destino: str, url: str, api_key: str, device_prefix: str, videos: list[Path]):
    """Manda los videos en tiempo real. Devuelve (frames, eventos_encolados, bytes_enviados, ms_servidor)."""
    ns = Namespace(destino=destino, url=url, api_key=api_key, timeout=30.0)
    sesion = requests.Session()
    frames = encolados = bytes_enviados = 0
    ms_servidor: list[float] = []
    for video in videos:
        lista = correr.leer_frames(video, FPS, 0.0, None, 80, 960)
        print(f"  {video.stem}: {len(lista)} frames")
        t0 = time.perf_counter() + 0.3
        for n, (_t, jpeg) in enumerate(lista):
            espera = t0 + n / FPS - time.perf_counter()
            if espera > 0:
                time.sleep(espera)
            estado, _rtt, cuerpo = correr.enviar(sesion, ns, f"{device_prefix}-{video.stem}", jpeg)
            if estado != 200:
                continue
            frames += 1
            bytes_enviados += len(jpeg)
            if cuerpo.get("queued_to_aws"):
                encolados += 1
            ms = cuerpo.get("latency_ms")
            if ms is not None and cuerpo.get("arranque_en_frio") is not True:
                ms_servidor.append(float(ms))
    return frames, encolados, bytes_enviados, ms_servidor


def guardar_fila(ruta: Path, fila: dict) -> None:
    filas = []
    if ruta.exists():
        with ruta.open(encoding="utf-8", newline="") as fh:
            filas = [f for f in csv.DictReader(fh) if f["modo"] != fila["modo"]]
    filas.append({k: fila[k] for k in COLUMNAS})
    orden = {"fog": 0, "reenviar_todo": 1, "nube": 2}
    filas.sort(key=lambda f: orden.get(f["modo"], 9))
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with ruta.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNAS)
        w.writeheader()
        w.writerows(filas)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--modo", required=True, choices=["fog", "reenviar_todo", "nube"])
    ap.add_argument("--fog-url", default="http://localhost:8000")
    ap.add_argument("--nube-url", default="")
    ap.add_argument("--api-key", default=os.environ.get("AWS_API_KEY", ""))
    ap.add_argument("--videos", type=Path, default=AQUI / "videos")
    ap.add_argument("--salida", type=Path, default=AQUI / "resultados" / "exp1_fog_vs_nube.csv")
    args = ap.parse_args()

    videos = [args.videos / f"{v}.mp4" for v in VIDEOS]
    sufijo = time.strftime("%H%M%S")
    prefijo = f"exp1-{args.modo}-{sufijo}"

    if args.modo == "nube":
        if not (args.nube_url and args.api_key):
            sys.exit("Para --modo nube hacen falta --nube-url y --api-key (o AWS_API_KEY).")
        frames, invocaciones, bytes_subidos, ms_srv = enviar_videos("nube", args.nube_url, args.api_key, prefijo, videos)
        invocaciones = frames
        costo_frame = costo_frame_nube(statistics.mean(ms_srv) if ms_srv else 200.0)
        costo_hora = costo_frame * FRAMES_POR_HORA
        escala = FRAMES_POR_HORA / frames
    else:
        antes = metricas(args.fog_url)
        frames, invocaciones, _bytes, _ms = enviar_videos("fog", args.fog_url, "", prefijo, videos)
        esperar_cola(args.fog_url)
        despues = metricas(args.fog_url)
        bytes_subidos = despues["bytes_to_cloud"] - antes["bytes_to_cloud"]
        escala = FRAMES_POR_HORA / frames
        costo_hora = costo_evento() * invocaciones * escala

    fila = {
        "modo": args.modo,
        "frames": frames,
        "invocaciones": invocaciones,
        "bytes_subidos": bytes_subidos,
        "costo_usd_hora": round(costo_hora, 4),
    }
    guardar_fila(args.salida, fila)
    print(f"\n{fila}\n(escala a una hora de video a 5 FPS: x{escala:.1f})\nGuardado en {args.salida}")


if __name__ == "__main__":
    main()
