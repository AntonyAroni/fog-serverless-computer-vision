#!/usr/bin/env python3
"""Experimento 4 — Corte de red de 60 s (Fase 9).

Manda el video `varias` al fog en tiempo real. A los 3 s corta la salida del fog hacia
internet durante 60 s (con `proxy_corte.py`), la restablece y mide:

  - `eventos_encolados`: eventos que el fog generó durante el corte (se quedan en su cola).
  - `eventos_perdidos`: eventos que el fog generó en toda la corrida y NO están en la nube
    al final (meta: 0). Se cuentan con `GET /events` y la key `lectura`.
  - `resincronizacion_s`: segundos desde que vuelve la conexión hasta que la cola del fog
    queda en cero.

Preparación (dos procesos, cada uno en su ventana, desde la raíz del repo):
    python experiments/proxy_corte.py
    $env:HTTPS_PROXY="http://127.0.0.1:8899"; $env:NO_PROXY="localhost,127.0.0.1"   # y arrancar el fog en esa ventana

Uso (con AWS_EVENTS_URL y AWS_API_KEY_LECTURA en el entorno):
    python experiments/exp4_corte_red.py --corridas 3
"""

from __future__ import annotations

import argparse
import csv
import os
import sys
import threading
import time
from argparse import Namespace
from pathlib import Path

import requests

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import correr  # noqa: E402

COLUMNAS = ["corrida", "duracion_corte_s", "eventos_encolados", "eventos_perdidos", "resincronizacion_s"]
FPS = 5.0


def metricas(url: str) -> dict:
    return requests.get(f"{url.rstrip('/')}/metrics", timeout=10).json()


def una_corrida(num: int, args, frames) -> dict:
    bandera: Path = args.bandera
    device_id = f"exp4-c{num}-{time.strftime('%H%M%S')}"
    ns = Namespace(destino="fog", url=args.fog_url, api_key="", timeout=30.0)
    sesion = requests.Session()
    t0 = time.perf_counter() + 0.3
    t_corte = {"ini": None, "fin": None}
    generados: list[float] = []  # instante (s desde t0) de cada evento encolado en el fog

    def controlar() -> None:
        time.sleep(max(0, t0 + args.inicio_corte_s - time.perf_counter()))
        bandera.touch()
        t_corte["ini"] = time.perf_counter() - t0
        time.sleep(args.duracion_corte_s)
        bandera.unlink(missing_ok=True)
        t_corte["fin"] = time.perf_counter() - t0

    hilo = threading.Thread(target=controlar)
    hilo.start()
    try:
        for n, (_t, jpeg) in enumerate(frames):
            espera = t0 + n / FPS - time.perf_counter()
            if espera > 0:
                time.sleep(espera)
            estado, _rtt, cuerpo = correr.enviar(sesion, ns, device_id, jpeg)
            if estado == 200 and cuerpo.get("queued_to_aws"):
                generados.append(time.perf_counter() - t0)
    finally:
        hilo.join()
        bandera.unlink(missing_ok=True)

    t_fin = t_corte["fin"]
    encolados = sum(1 for g in generados if t_corte["ini"] <= g <= t_fin)

    # Esperar a que la cola se vacíe y anotar cuándo.
    t_vacia = None
    while time.perf_counter() - t0 < t_fin + args.espera_max_s:
        if metricas(args.fog_url).get("pendientes", 1) == 0:
            t_vacia = time.perf_counter() - t0
            break
        time.sleep(0.5)
    resinc = round(max(0.0, (t_vacia if t_vacia is not None else t_fin + args.espera_max_s) - t_fin), 1)

    # Contar lo que llegó a la nube.
    time.sleep(3)
    en_nube = 0
    siguiente = None
    while True:
        params = {"device_id": device_id, "limit": 100}
        if siguiente:
            params["next"] = siguiente
        r = requests.get(
            f"{args.api_url}/events", params=params,
            headers={"x-api-key": args.api_key_lectura}, timeout=30,
        )
        r.raise_for_status()
        cuerpo = r.json()
        en_nube += len(cuerpo.get("items", []))
        siguiente = cuerpo.get("next")
        if not siguiente:
            break
    perdidos = max(0, len(generados) - en_nube)
    print(
        f"corrida {num}: generados {len(generados)} · encolados en el corte {encolados} · "
        f"en la nube {en_nube} · perdidos {perdidos} · resincronización {resinc} s",
        flush=True,
    )
    return {
        "corrida": num,
        "duracion_corte_s": round(t_fin - t_corte["ini"], 1),
        "eventos_encolados": encolados,
        "eventos_perdidos": perdidos,
        "resincronizacion_s": resinc,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fog-url", default="http://localhost:8000")
    ap.add_argument("--api-url", default=os.environ.get("AWS_EVENTS_URL", "").removesuffix("/events"))
    ap.add_argument("--api-key-lectura", default=os.environ.get("AWS_API_KEY_LECTURA", ""))
    ap.add_argument("--bandera", type=Path, default=AQUI / "resultados" / "crudo" / "corte.flag")
    ap.add_argument("--corridas", type=int, default=3)
    ap.add_argument("--duracion-corte-s", type=float, default=60.0)
    ap.add_argument("--inicio-corte-s", type=float, default=3.0)
    ap.add_argument("--espera-max-s", type=float, default=300.0)
    ap.add_argument("--video", type=Path, default=AQUI / "videos" / "varias.mp4")
    ap.add_argument("--salida", type=Path, default=AQUI / "resultados" / "exp4_corte_red.csv")
    args = ap.parse_args()
    if not (args.api_url and args.api_key_lectura):
        sys.exit("Faltan AWS_EVENTS_URL y AWS_API_KEY_LECTURA (o --api-url y --api-key-lectura).")

    frames = correr.leer_frames(args.video, FPS, 0.0, None, 80, 960)
    filas = [una_corrida(i + 1, args, frames) for i in range(args.corridas)]
    args.salida.parent.mkdir(parents=True, exist_ok=True)
    with args.salida.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNAS)
        w.writeheader()
        w.writerows(filas)
    print(f"Guardado en {args.salida}", flush=True)


if __name__ == "__main__":
    main()
