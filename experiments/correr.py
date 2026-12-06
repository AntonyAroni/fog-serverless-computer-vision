#!/usr/bin/env python3
"""Manda un video al fog o a la nube como si fuera la cámara del celular.

Cada frame se envía como JPEG, igual que la app, y cada respuesta queda en un
CSV (una fila por frame). Sirve para los experimentos 1, 2, 3, 4 y 5 de la Fase 9.

Ejemplos (desde la raíz del repo):

    # Contra el fog de esta laptop, 5 FPS, 1 flujo
    python experiments/correr.py --video experiments/videos/entra_sale.mp4 \
        --destino fog --url http://localhost:8000 --fps 5

    # Contra la nube (POST /infer), 4 flujos a la vez
    python experiments/correr.py --video experiments/videos/varias.mp4 \
        --destino nube --url https://<api>.execute-api.us-east-1.amazonaws.com/dev \
        --api-key "$AWS_API_KEY" --fps 5 --flujos 4

Dependencias: `pip install -r experiments/requirements.txt`.
"""

from __future__ import annotations

import argparse
import csv
import os
import statistics
import sys
import threading
import time
from pathlib import Path

import cv2
import requests

COLUMNAS = [
    "flujo",
    "frame",
    "t_video_s",
    "t_envio_s",
    "rtt_ms",
    "estado",
    "bytes_enviados",
    "latencia_servidor_ms",
    "event_type",
    "encolado_a_aws",
    "arranque_en_frio",
    "detecciones",
]


def leer_frames(ruta: Path, fps_envio: float, inicio: float, fin: float | None, calidad: int, max_lado: int):
    """Devuelve [(t_video_s, jpeg_bytes)] a `fps_envio` cuadros por segundo del video."""
    cap = cv2.VideoCapture(str(ruta))
    if not cap.isOpened():
        sys.exit(f"No se pudo abrir el video: {ruta}")
    fps_video = cap.get(cv2.CAP_PROP_FPS) or 30.0
    paso = max(1, round(fps_video / fps_envio))
    frames: list[tuple[float, bytes]] = []
    i = 0
    while True:
        ok, img = cap.read()
        if not ok:
            break
        t = i / fps_video
        i += 1
        if t < inicio or (fin is not None and t > fin):
            continue
        if (i - 1) % paso:
            continue
        lado = max(img.shape[:2])
        if max_lado and lado > max_lado:
            f = max_lado / lado
            img = cv2.resize(img, None, fx=f, fy=f, interpolation=cv2.INTER_AREA)
        ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, calidad])
        if ok:
            frames.append((round(t, 3), buf.tobytes()))
    cap.release()
    if not frames:
        sys.exit("El video no produjo frames (revisa --inicio y --fin).")
    return frames


def enviar(sesion: requests.Session, args, device_id: str, jpeg: bytes):
    """Una petición. Devuelve (estado, rtt_ms, cuerpo_json_o_{})."""
    t0 = time.perf_counter()
    try:
        if args.destino == "fog":
            r = sesion.post(
                f"{args.url.rstrip('/')}/infer",
                params={"device_id": device_id},
                files={"frame": ("frame.jpg", jpeg, "image/jpeg")},
                timeout=args.timeout,
            )
        else:
            r = sesion.post(
                f"{args.url.rstrip('/')}/infer",
                params={"device_id": device_id},
                data=jpeg,
                headers={"Content-Type": "image/jpeg", "x-api-key": args.api_key},
                timeout=args.timeout,
            )
        rtt = (time.perf_counter() - t0) * 1000
        try:
            cuerpo = r.json()
        except ValueError:
            cuerpo = {}
        return r.status_code, rtt, cuerpo
    except requests.RequestException as exc:
        rtt = (time.perf_counter() - t0) * 1000
        return type(exc).__name__, rtt, {}


def flujo(num: int, frames, args, filas: list, candado: threading.Lock, t_inicio: float):
    """Envía los frames de un flujo al ritmo de --fps (si el servidor tarda más, se atrasa)."""
    device_id = f"{args.device_id}-{num}" if args.flujos > 1 else args.device_id
    sesion = requests.Session()
    intervalo = 1.0 / args.fps
    for n, (t_video, jpeg) in enumerate(frames):
        objetivo = t_inicio + n * intervalo
        espera = objetivo - time.perf_counter()
        if espera > 0:
            time.sleep(espera)
        t_envio = time.perf_counter() - t_inicio
        estado, rtt, cuerpo = enviar(sesion, args, device_id, jpeg)
        detecciones = cuerpo.get("counts", {})
        fila = {
            "flujo": num,
            "frame": n,
            "t_video_s": t_video,
            "t_envio_s": round(t_envio, 3),
            "rtt_ms": round(rtt, 1),
            "estado": estado,
            "bytes_enviados": len(jpeg),
            "latencia_servidor_ms": cuerpo.get("fog_latency_ms", cuerpo.get("latency_ms", "")),
            "event_type": cuerpo.get("event_type") or "",
            "encolado_a_aws": cuerpo.get("queued_to_aws", ""),
            "arranque_en_frio": cuerpo.get("arranque_en_frio", ""),
            "detecciones": ";".join(f"{k}={v}" for k, v in sorted(detecciones.items())),
        }
        with candado:
            filas.append(fila)


def p95(valores: list[float]) -> float:
    if not valores:
        return 0.0
    orden = sorted(valores)
    return orden[min(len(orden) - 1, int(round(0.95 * (len(orden) - 1))))]


def resumen(filas: list[dict], duracion: float, args) -> None:
    ok = [f for f in filas if f["estado"] == 200]
    rtts = [f["rtt_ms"] for f in ok]
    eventos = [f for f in ok if f["event_type"]]
    frios = [f for f in ok if f["arranque_en_frio"] is True]
    print()
    print(f"Destino: {args.destino} · flujos: {args.flujos} · fps pedidos: {args.fps}")
    print(f"Peticiones: {len(filas)} · 200 OK: {len(ok)} · fallidas: {len(filas) - len(ok)}")
    if rtts:
        print(f"Ida y vuelta: media {statistics.mean(rtts):.1f} ms · p95 {p95(rtts):.1f} ms")
    print(f"FPS atendidos (total): {len(ok) / duracion:.2f}" if duracion else "")
    print(f"Bytes subidos: {sum(f['bytes_enviados'] for f in ok)}")
    if args.destino == "fog":
        print(f"Frames con evento: {len(eventos)}")
    else:
        print(f"Arranques en frío: {len(frios)}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--video", required=True, type=Path)
    ap.add_argument("--destino", required=True, choices=["fog", "nube"])
    ap.add_argument("--url", required=True, help="fog: http://IP:8000 · nube: la ApiUrl del stack")
    ap.add_argument("--api-key", default=os.environ.get("AWS_API_KEY", ""), help="solo para la nube (o variable AWS_API_KEY)")
    ap.add_argument("--fps", type=float, default=5.0, help="cuadros por segundo que se envían por flujo (default 5)")
    ap.add_argument("--flujos", type=int, default=1, help="flujos en paralelo, cada uno con su device_id")
    ap.add_argument("--device-id", default="exp-cam")
    ap.add_argument("--inicio", type=float, default=0.0, help="segundo del video donde empezar")
    ap.add_argument("--fin", type=float, default=None, help="segundo del video donde terminar")
    ap.add_argument("--calidad-jpeg", type=int, default=80)
    ap.add_argument("--max-lado", type=int, default=960, help="reduce el lado mayor a este valor (0 = sin reducir)")
    ap.add_argument("--timeout", type=float, default=30.0)
    ap.add_argument("--salida", type=Path, default=None, help="CSV por frame (default: experiments/resultados/crudo/<video>_<destino>_<fps>fps_<flujos>f.csv)")
    args = ap.parse_args()

    if args.destino == "nube" and not args.api_key:
        sys.exit("Para --destino nube hace falta --api-key (o la variable AWS_API_KEY).")
    if args.fps <= 0 or args.flujos < 1:
        sys.exit("--fps debe ser > 0 y --flujos >= 1.")

    frames = leer_frames(args.video, args.fps, args.inicio, args.fin, args.calidad_jpeg, args.max_lado)
    print(f"{len(frames)} frames de {args.video.name} a {args.fps} fps, {args.flujos} flujo(s).")

    salida = args.salida or (
        Path(__file__).parent / "resultados" / "crudo"
        / f"{args.video.stem}_{args.destino}_{args.fps:g}fps_{args.flujos}f.csv"
    )
    salida.parent.mkdir(parents=True, exist_ok=True)

    filas: list[dict] = []
    candado = threading.Lock()
    t_inicio = time.perf_counter() + 0.5
    hilos = [
        threading.Thread(target=flujo, args=(i + 1, frames, args, filas, candado, t_inicio))
        for i in range(args.flujos)
    ]
    for h in hilos:
        h.start()
    for h in hilos:
        h.join()
    duracion = time.perf_counter() - t_inicio

    filas.sort(key=lambda f: (f["flujo"], f["frame"]))
    with salida.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNAS)
        w.writeheader()
        w.writerows(filas)
    print(f"CSV por frame: {salida}")
    resumen(filas, duracion, args)


if __name__ == "__main__":
    main()
