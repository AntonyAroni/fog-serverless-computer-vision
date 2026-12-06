#!/usr/bin/env python3
"""Experimento 5b — Ráfaga hacia la nube (Fase 9).

Simula varios nodos fog que mandan eventos a `POST /events` a la vez y mide qué pasa en
la nube. Sube la carga por escalones (1, 5, 10 y 20 nodos, cada uno a ~10 eventos/s,
durante 60 s, con 60 s de pausa entre escalones) y después lee de CloudWatch, para la
ventana de cada escalón:

  - `mensajes_max_cola`: máximo de mensajes esperando en la cola SQS `eventos`.
  - `lambdas_rechazadas`: invocaciones rechazadas (Throttles) de `procesar_eventos`.
  - `mensajes_dlq`: máximo de mensajes en la cola de mensajes muertos (DLQ).

y de las respuestas de la API: `eventos_aceptados` (202) y `peticiones_429` (el límite
del plan de uso de la key `fog`, que es de 20 peticiones/s con ráfagas de 40).

Los eventos usan `device_id` y `fog_node_id` que empiezan con `exp5b-`, así se distinguen
de los reales. Avisar al grupo antes de correrlo: puede saltar la alarma de la DLQ.

Uso (desde la raíz del repo, con AWS_EVENTS_URL y AWS_API_KEY en el entorno y el perfil
`fogcv` de la AWS CLI):
    python experiments/exp5b_rafaga_nube.py
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import subprocess
import sys
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

AQUI = Path(__file__).resolve().parent
COLUMNAS = [
    "nodos", "mensajes_max_cola", "lambdas_rechazadas", "mensajes_dlq",
    "eventos_aceptados", "peticiones_429",
]


def iso(t: datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def nodo(num: int, args, fin: float, cuentas: dict, candado: threading.Lock) -> None:
    """Un nodo simulado: manda eventos a ~args.eventos_por_s por segundo hasta `fin`."""
    sesion = requests.Session()
    cabeceras = {"x-api-key": args.api_key, "Content-Type": "application/json"}
    intervalo = 1.0 / args.eventos_por_s
    base_ms = int(time.time() * 1000)
    n = 0
    proximo = time.perf_counter()
    while time.perf_counter() < fin:
        espera = proximo - time.perf_counter()
        if espera > 0:
            time.sleep(espera)
        proximo += intervalo
        ts = datetime.fromtimestamp((base_ms + n) / 1000, tz=timezone.utc)
        n += 1
        cuerpo = {
            "device_id": f"exp5b-cam-{num}",
            "fog_node_id": f"exp5b-nodo-{num}",
            "timestamp": ts.strftime("%Y-%m-%dT%H:%M:%S.") + f"{ts.microsecond // 1000:03d}Z",
            "event_type": "state_change",
            "label": "person",
            "confidence": 0.9,
            "count": 1,
            "counts": {"person": 1},
        }
        try:
            r = sesion.post(args.api_url + "/events", headers=cabeceras, data=json.dumps(cuerpo), timeout=10)
            codigo = r.status_code
        except requests.RequestException:
            codigo = 0
        with candado:
            cuentas[codigo] = cuentas.get(codigo, 0) + 1


def aws(*partes: str) -> dict:
    cmd = ["aws", *partes, "--profile", "fogcv", "--region", "us-east-1", "--output", "json"]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if res.returncode:
        raise RuntimeError(res.stderr.strip()[:300])
    return json.loads(res.stdout or "{}")


def metrica(ns: str, nombre: str, dim: tuple[str, str], t0: datetime, t1: datetime, stat: str) -> float:
    datos = aws(
        "cloudwatch", "get-metric-statistics", "--namespace", ns, "--metric-name", nombre,
        "--dimensions", f"Name={dim[0]},Value={dim[1]}", "--start-time", iso(t0), "--end-time", iso(t1),
        "--period", "60", "--statistics", stat,
    )
    valores = [p[stat] for p in datos.get("Datapoints", [])]
    if not valores:  # SQS y Lambda no publican puntos mientras no hay actividad: es 0
        return 0.0
    return max(valores) if stat == "Maximum" else sum(valores)


def cola_visible(nombre: str) -> int:
    url = aws("sqs", "get-queue-url", "--queue-name", nombre)["QueueUrl"]
    attrs = aws("sqs", "get-queue-attributes", "--queue-url", url, "--attribute-names", "ApproximateNumberOfMessages")
    return int(attrs["Attributes"]["ApproximateNumberOfMessages"])


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--api-url", default=os.environ.get("AWS_EVENTS_URL", "").removesuffix("/events"))
    ap.add_argument("--api-key", default=os.environ.get("AWS_API_KEY", ""))
    ap.add_argument("--entorno", default="dev")
    ap.add_argument("--nodos", type=int, nargs="+", default=[1, 5, 10, 20])
    ap.add_argument("--eventos-por-s", type=float, default=10.0, help="por nodo")
    ap.add_argument("--duracion-s", type=float, default=60.0)
    ap.add_argument("--pausa-s", type=float, default=60.0)
    ap.add_argument("--max-cola", type=int, default=3000, help="si la cola pasa de esto, no se sube más la carga")
    ap.add_argument("--espera-cw-s", type=float, default=240.0, help="espera a que CloudWatch publique las métricas")
    ap.add_argument("--salida", type=Path, default=AQUI / "resultados" / "exp5b_rafaga_nube.csv")
    args = ap.parse_args()
    if not (args.api_url and args.api_key):
        sys.exit("Faltan AWS_EVENTS_URL y AWS_API_KEY (o --api-url y --api-key).")

    cola, dlq = f"fogcv-{args.entorno}-eventos", f"fogcv-{args.entorno}-eventos-dlq"
    funcion = f"fogcv-{args.entorno}-procesar-eventos"
    ventanas = []
    for k, n in enumerate(args.nodos):
        if k:
            print(f"pausa de {args.pausa_s:g} s...", flush=True)
            time.sleep(args.pausa_s)
        visibles = cola_visible(cola)
        if visibles > args.max_cola:
            print(f"La cola tiene {visibles} mensajes (> {args.max_cola}): no subo más la carga.", flush=True)
            break
        cuentas: dict[int, int] = {}
        candado = threading.Lock()
        t_ini = datetime.now(timezone.utc)
        fin = time.perf_counter() + args.duracion_s
        hilos = [threading.Thread(target=nodo, args=(i + 1, args, fin, cuentas, candado)) for i in range(n)]
        for h in hilos:
            h.start()
        for h in hilos:
            h.join()
        t_fin = datetime.now(timezone.utc)
        ventanas.append((n, t_ini, t_fin, dict(cuentas)))
        print(
            f"{n} nodo(s): 202={cuentas.get(202, 0)} · 429={cuentas.get(429, 0)} · "
            f"otros={sum(v for c, v in cuentas.items() if c not in (202, 429))}",
            flush=True,
        )

    crudo = args.salida.parent / "crudo" / "exp5b_ventanas.json"
    crudo.parent.mkdir(parents=True, exist_ok=True)
    crudo.write_text(json.dumps([[n, iso(a), iso(b), c] for n, a, b, c in ventanas]), encoding="utf-8")
    print(f"Espero {args.espera_cw_s:g} s a que CloudWatch publique las métricas...", flush=True)
    time.sleep(args.espera_cw_s)
    filas = []
    for n, t_ini, t_fin, cuentas in ventanas:
        t0, t1 = t_ini - timedelta(seconds=60), t_fin + timedelta(seconds=60)
        fila = {
            "nodos": n,
            "mensajes_max_cola": int(metrica("AWS/SQS", "ApproximateNumberOfMessagesVisible", ("QueueName", cola), t0, t1, "Maximum")),
            "lambdas_rechazadas": int(metrica("AWS/Lambda", "Throttles", ("FunctionName", funcion), t0, t1, "Sum")),
            "mensajes_dlq": int(metrica("AWS/SQS", "ApproximateNumberOfMessagesVisible", ("QueueName", dlq), t0, t1, "Maximum")),
            "eventos_aceptados": cuentas.get(202, 0),
            "peticiones_429": cuentas.get(429, 0),
        }
        filas.append(fila)
        print(fila, flush=True)
    args.salida.parent.mkdir(parents=True, exist_ok=True)
    with args.salida.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNAS)
        w.writeheader()
        w.writerows(filas)
    print(f"Guardado en {args.salida}", flush=True)


if __name__ == "__main__":
    main()
