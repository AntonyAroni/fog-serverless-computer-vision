#!/usr/bin/env python3
"""Proxy local para simular un corte de internet del fog (Experimento 4).

Es un proxy HTTP `CONNECT` mínimo. El fog manda su tráfico hacia AWS por aquí
(variable `HTTPS_PROXY`). Mientras exista el archivo bandera, el proxy rechaza las
conexiones nuevas y cierra las que estaban abiertas: para el fog es igual que perder
la conexión a internet. Al borrar el archivo, todo vuelve a pasar.

El tráfico entre el celular y el fog (red local) no pasa por aquí y no se corta.

    python experiments/proxy_corte.py [--puerto 8899] [--bandera experiments/resultados/crudo/corte.flag]

Arrancar el fog con:   $env:HTTPS_PROXY="http://127.0.0.1:8899"; $env:NO_PROXY="localhost,127.0.0.1"
"""

from __future__ import annotations

import argparse
import asyncio
from pathlib import Path


async def tuberia(origen: asyncio.StreamReader, destino: asyncio.StreamWriter) -> None:
    try:
        while data := await origen.read(65536):
            destino.write(data)
            await destino.drain()
    except (ConnectionError, asyncio.CancelledError, OSError):
        pass
    finally:
        destino.close()


async def main_async(puerto: int, bandera: Path) -> None:
    activos: set[asyncio.StreamWriter] = set()

    async def cliente(lector: asyncio.StreamReader, escritor: asyncio.StreamWriter) -> None:
        try:
            linea = (await lector.readline()).decode("latin-1").strip()
            while (await lector.readline()).strip():  # descarta los headers
                pass
            partes = linea.split()
            if len(partes) < 2 or partes[0] != "CONNECT":
                escritor.write(b"HTTP/1.1 405 Method Not Allowed\r\n\r\n")
                return
            if bandera.exists():
                escritor.write(b"HTTP/1.1 503 Service Unavailable\r\n\r\n")
                return
            host, _, port = partes[1].rpartition(":")
            remoto_l, remoto_e = await asyncio.open_connection(host, int(port))
            escritor.write(b"HTTP/1.1 200 Connection established\r\n\r\n")
            await escritor.drain()
            activos.update((escritor, remoto_e))
            await asyncio.gather(tuberia(lector, remoto_e), tuberia(remoto_l, escritor))
            activos.discard(remoto_e)
        except (ConnectionError, OSError):
            pass
        finally:
            activos.discard(escritor)
            escritor.close()

    async def vigilar() -> None:
        estaba_cortado = False
        while True:
            cortado = bandera.exists()
            if cortado and not estaba_cortado:
                print("CORTE: cerrando conexiones abiertas", flush=True)
                for w in list(activos):
                    w.close()
                activos.clear()
            if estaba_cortado and not cortado:
                print("RESTABLECIDO", flush=True)
            estaba_cortado = cortado
            await asyncio.sleep(0.1)

    servidor = await asyncio.start_server(cliente, "127.0.0.1", puerto)
    print(f"Proxy en 127.0.0.1:{puerto}; bandera: {bandera}", flush=True)
    async with servidor:
        await asyncio.gather(servidor.serve_forever(), vigilar())


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--puerto", type=int, default=8899)
    ap.add_argument("--bandera", type=Path, default=Path(__file__).resolve().parent / "resultados" / "crudo" / "corte.flag")
    args = ap.parse_args()
    args.bandera.parent.mkdir(parents=True, exist_ok=True)
    args.bandera.unlink(missing_ok=True)
    asyncio.run(main_async(args.puerto, args.bandera))


if __name__ == "__main__":
    main()
