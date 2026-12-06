#!/usr/bin/env python3
"""Experimento 5a — Carga sobre el fog (Fase 9).

Manda el video `varias` al fog con 1, 2 y 4 flujos a la vez (cada flujo es un celular
simulado con su propio `device_id`, a 5 FPS) y mide:

  - `fps_atendidos`: respuestas 200 por segundo, sumando todos los flujos.
  - `latencia_media_ms` y `latencia_p95_ms`: tiempo de ida y vuelta de cada frame.

Si el fog no da abasto, los flujos se atrasan: los FPS atendidos dejan de subir con
el número de flujos y la latencia crece.

Uso (desde la raíz del repo, con el fog corriendo):
    python experiments/exp5a_carga_fog.py --url http://localhost:8000
"""

from __future__ import annotations

import argparse
import csv
import statistics
import sys
import threading
import time
from argparse import Namespace
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import correr  # noqa: E402

COLUMNAS = ["flujos", "fps_atendidos", "latencia_media_ms", "latencia_p95_ms"]


def correr_flujos(n_flujos: int, frames, args) -> dict:
    ns = Namespace(
        destino="fog", url=args.url, api_key="", timeout=30.0,
        fps=args.fps, flujos=n_flujos, device_id=f"exp5a-{n_flujos}f-{time.strftime('%H%M%S')}",
    )
    filas: list[dict] = []
    candado = threading.Lock()
    t0 = time.perf_counter() + 0.5
    hilos = [threading.Thread(target=correr.flujo, args=(i + 1, frames, ns, filas, candado, t0)) for i in range(n_flujos)]
    for h in hilos:
        h.start()
    for h in hilos:
        h.join()
    duracion = time.perf_counter() - t0
    ok = [f for f in filas if f["estado"] == 200]
    rtts = [f["rtt_ms"] for f in ok]
    return {
        "flujos": n_flujos,
        "fps_atendidos": round(len(ok) / duracion, 2),
        "latencia_media_ms": round(statistics.mean(rtts), 1),
        "latencia_p95_ms": round(correr.p95(rtts), 1),
        "_fallidas": len(filas) - len(ok),
        "_pedidos": n_flujos * args.fps,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", default="http://localhost:8000")
    ap.add_argument("--fps", type=float, default=5.0, help="FPS por flujo")
    ap.add_argument("--flujos", type=int, nargs="+", default=[1, 2, 4])
    ap.add_argument("--video", type=Path, default=AQUI / "videos" / "varias.mp4")
    ap.add_argument("--salida", type=Path, default=AQUI / "resultados" / "exp5a_carga_fog.csv")
    args = ap.parse_args()

    frames = correr.leer_frames(args.video, args.fps, 0.0, None, 80, 960)
    print(f"{len(frames)} frames de {args.video.name}", flush=True)
    resultados = []
    for n in args.flujos:
        r = correr_flujos(n, frames, args)
        resultados.append(r)
        print(
            f"{n} flujo(s): pedidos {r['_pedidos']:g} FPS · atendidos {r['fps_atendidos']} FPS · "
            f"latencia media {r['latencia_media_ms']} ms · p95 {r['latencia_p95_ms']} ms · fallidas {r['_fallidas']}",
            flush=True,
        )
        time.sleep(3)

    args.salida.parent.mkdir(parents=True, exist_ok=True)
    with args.salida.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNAS)
        w.writeheader()
        w.writerows({k: r[k] for k in COLUMNAS} for r in resultados)
    print(f"Guardado en {args.salida}", flush=True)


if __name__ == "__main__":
    main()
