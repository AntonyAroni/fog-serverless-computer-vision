#!/usr/bin/env python3
"""Experimento 2 — Latencia (Fase 9).

Mide el tiempo de ida y vuelta de un frame desde la "cámara" (este script) hasta la
respuesta, por dos rutas:
  - `fog`: edge -> fog (laptop) -> respuesta.
  - `nube`: edge -> API Gateway -> Lambda `inferir_nube` -> respuesta.

Manda los 3 videos de `experiments/videos/` a 5 FPS, un flujo, una ruta después de
la otra. Reporta la media y el p95 SIN los arranques en frío de la nube, que se
cuentan aparte en `arranques_en_frio` (la petición con `arranque_en_frio: true`).

Uso (desde la raíz del repo; el fog corriendo y AWS_EVENTS_URL / AWS_API_KEY en el entorno):
    python experiments/exp2_latencia.py --fog-url http://localhost:8000 --nube-url https://<api>/dev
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
COLUMNAS = ["ruta", "media_ms", "p95_ms", "n", "arranques_en_frio"]


def medir(ruta: str, url: str, api_key: str, videos: list[Path], fps: float) -> dict:
    ns = Namespace(destino=ruta, url=url, api_key=api_key, timeout=30.0)
    sesion = requests.Session()
    rtts: list[float] = []
    frios: list[float] = []
    fallidas = 0
    for video in videos:
        frames = correr.leer_frames(video, fps, 0.0, None, 80, 960)
        print(f"  {ruta}: {video.stem} ({len(frames)} frames)")
        t0 = time.perf_counter() + 0.3
        for n, (_t, jpeg) in enumerate(frames):
            espera = t0 + n / fps - time.perf_counter()
            if espera > 0:
                time.sleep(espera)
            estado, rtt, cuerpo = correr.enviar(sesion, ns, f"exp2-{ruta}", jpeg)
            if estado != 200:
                fallidas += 1
            elif cuerpo.get("arranque_en_frio") is True:
                frios.append(rtt)
            else:
                rtts.append(rtt)
    if fallidas:
        print(f"  aviso: {fallidas} peticiones fallidas en {ruta}")
    return {
        "ruta": ruta,
        "media_ms": round(statistics.mean(rtts), 1),
        "p95_ms": round(correr.p95(rtts), 1),
        "n": len(rtts),
        "arranques_en_frio": len(frios),
        "_frios_ms": [round(x) for x in frios],
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fog-url", default="http://localhost:8000")
    ap.add_argument("--nube-url", required=True)
    ap.add_argument("--api-key", default=os.environ.get("AWS_API_KEY", ""))
    ap.add_argument("--fps", type=float, default=5.0)
    ap.add_argument("--videos", type=Path, default=AQUI / "videos")
    ap.add_argument("--salida", type=Path, default=AQUI / "resultados" / "exp2_latencia.csv")
    args = ap.parse_args()
    if not args.api_key:
        sys.exit("Falta --api-key (o la variable AWS_API_KEY).")

    videos = [args.videos / f"{v}.mp4" for v in VIDEOS]
    filas = [
        medir("fog", args.fog_url, "", videos, args.fps),
        medir("nube", args.nube_url, args.api_key, videos, args.fps),
    ]
    args.salida.parent.mkdir(parents=True, exist_ok=True)
    with args.salida.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNAS)
        w.writeheader()
        w.writerows({k: f[k] for k in COLUMNAS} for f in filas)
    for f in filas:
        extra = f" · arranques en frío (ms): {f['_frios_ms']}" if f["_frios_ms"] else ""
        print(f"{f['ruta']}: media {f['media_ms']} ms · p95 {f['p95_ms']} ms · n {f['n']}{extra}")
    print(f"Guardado en {args.salida}")


if __name__ == "__main__":
    main()
