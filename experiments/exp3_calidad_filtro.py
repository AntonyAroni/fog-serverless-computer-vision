#!/usr/bin/env python3
"""Experimento 3 — Calidad del filtro del fog (Fase 9).

Manda los 3 videos de `experiments/videos/` al fog en tiempo real y compara los
eventos que genera con los cambios reales anotados en `videos/referencia.csv`.
Guarda una fila por versión en `resultados/exp3_calidad_filtro.csv`.

Reglas de comparación (se aplican igual a todas las versiones):
  - Los eventos `heartbeat` no cuentan: no son un cambio de la escena.
  - Los eventos de los primeros 2 s no cuentan: son el estado inicial de la escena.
  - Los cambios reales de los últimos 2 s del video no cuentan: el filtro necesita
    3 frames seguidos para confirmarlos y el video termina antes.
  - Un cambio real queda detectado si hay un evento a +-2 s de su segundo. Cada
    evento detecta como máximo un cambio. Los eventos que sobran son `eventos_falsos`.

Versiones:
  - `fog`: el fog con su filtro normal (STABILITY_FRAMES=3).
  - `prototipo`: el mismo fog arrancado con STABILITY_FRAMES=1, o sea, sin filtro de
    estabilidad, como el prototipo que dejaba pasar el parpadeo de YOLO.
    Arrancar el fog así:  $env:STABILITY_FRAMES="1"  antes de iniciar uvicorn.

Uso (desde la raíz del repo, con el fog corriendo):
    python experiments/exp3_calidad_filtro.py --version fog --url http://localhost:8000
"""

from __future__ import annotations

import argparse
import csv
import sys
import time
from argparse import Namespace
from pathlib import Path

import cv2
import requests

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import correr  # noqa: E402

VIDEOS = ["quieta", "entra_sale", "varias"]
TOLERANCIA_S = 2.0
IGNORAR_INICIO_S = 2.0
IGNORAR_FINAL_S = 2.0
TIPOS_CAMBIO = {"new_detection", "state_change", "low_confidence", "scene_cleared"}
COLUMNAS = ["version", "eventos_por_minuto", "cambios_reales", "cambios_perdidos", "eventos_falsos"]


def leer_referencia(ruta: Path) -> dict[str, list[float]]:
    cambios: dict[str, list[float]] = {}
    with ruta.open(encoding="utf-8", newline="") as fh:
        for fila in csv.DictReader(fh):
            cambios.setdefault(fila["video"], [])
            if fila["segundo"].strip():
                cambios[fila["video"]].append(float(fila["segundo"]))
    return cambios


def duracion(ruta: Path) -> float:
    cap = cv2.VideoCapture(str(ruta))
    n, fps = cap.get(cv2.CAP_PROP_FRAME_COUNT), cap.get(cv2.CAP_PROP_FPS) or 30.0
    cap.release()
    return n / fps


def correr_video(video: Path, args, device_id: str) -> list[tuple[float, str]]:
    """Envía el video en tiempo real. Devuelve [(t_video_s, event_type)] de los frames con evento."""
    frames = correr.leer_frames(video, args.fps, 0.0, None, 80, 960)
    ns = Namespace(destino="fog", url=args.url, api_key="", timeout=30.0)
    sesion = requests.Session()
    eventos: list[tuple[float, str]] = []
    t0 = time.perf_counter() + 0.3
    for n, (t_video, jpeg) in enumerate(frames):
        espera = t0 + n / args.fps - time.perf_counter()
        if espera > 0:
            time.sleep(espera)
        estado, _rtt, cuerpo = correr.enviar(sesion, ns, device_id, jpeg)
        if estado != 200:
            print(f"  aviso: frame {n} respondió {estado}")
            continue
        if cuerpo.get("event_type"):
            eventos.append((t_video, cuerpo["event_type"]))
    return eventos


def comparar(eventos: list[tuple[float, str]], cambios: list[float], dur: float):
    """Devuelve (eventos_validos, cambios_reales, perdidos, falsos)."""
    validos = [t for t, tipo in eventos if tipo in TIPOS_CAMBIO and t >= IGNORAR_INICIO_S]
    reales = [c for c in cambios if c <= dur - IGNORAR_FINAL_S]
    libres = sorted(validos)
    perdidos = 0
    for c in sorted(reales):
        candidato = next((t for t in libres if abs(t - c) <= TOLERANCIA_S), None)
        if candidato is None:
            perdidos += 1
        else:
            libres.remove(candidato)
    return len(validos), len(reales), perdidos, len(libres)


def guardar_fila(ruta: Path, fila: dict) -> None:
    filas = []
    if ruta.exists():
        with ruta.open(encoding="utf-8", newline="") as fh:
            filas = [f for f in csv.DictReader(fh) if f["version"] != fila["version"]]
    filas.append({k: fila[k] for k in COLUMNAS})
    orden = {"prototipo": 0, "fog": 1}
    filas.sort(key=lambda f: orden.get(f["version"], 9))
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with ruta.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNAS)
        w.writeheader()
        w.writerows(filas)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", required=True, choices=["fog", "prototipo"])
    ap.add_argument("--url", default="http://localhost:8000")
    ap.add_argument("--fps", type=float, default=5.0)
    ap.add_argument("--videos", type=Path, default=AQUI / "videos")
    ap.add_argument("--salida", type=Path, default=AQUI / "resultados" / "exp3_calidad_filtro.csv")
    args = ap.parse_args()

    referencia = leer_referencia(args.videos / "referencia.csv")
    sufijo = time.strftime("%H%M%S")
    total_validos = total_reales = total_perdidos = total_falsos = 0
    total_s = 0.0
    detalle = []
    for nombre in VIDEOS:
        video = args.videos / f"{nombre}.mp4"
        dur = duracion(video)
        print(f"{nombre}: {dur:.0f} s en tiempo real...")
        eventos = correr_video(video, args, f"exp3-{args.version}-{nombre}-{sufijo}")
        v, r, p, f = comparar(eventos, referencia.get(nombre, []), dur)
        print(f"  eventos {v} · cambios reales {r} · perdidos {p} · falsos {f}")
        detalle.append((nombre, dur, eventos))
        total_validos += v
        total_reales += r
        total_perdidos += p
        total_falsos += f
        total_s += dur
        time.sleep(1)

    fila = {
        "version": args.version,
        "eventos_por_minuto": round(total_validos / (total_s / 60), 2),
        "cambios_reales": total_reales,
        "cambios_perdidos": total_perdidos,
        "eventos_falsos": total_falsos,
    }
    guardar_fila(args.salida, fila)

    crudo = args.salida.parent / "crudo" / f"exp3_detalle_{args.version}.csv"
    crudo.parent.mkdir(parents=True, exist_ok=True)
    with crudo.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["video", "t_video_s", "event_type"])
        for nombre, _dur, eventos in detalle:
            for t, tipo in eventos:
                w.writerow([nombre, t, tipo])
    print(f"\n{fila}\nGuardado en {args.salida}")


if __name__ == "__main__":
    main()
