# Experimentos (Fase 9)

Mide lo que el proyecto afirma, con un comando por experimento. Los resultados quedan en `resultados/*.csv`, con el formato de [`panel/README.md`](../panel/README.md#formato-de-los-resultados-fase-9), y el panel los grafica en la vista **Fog vs nube** al publicarse.

| Experimento | Script | CSV |
|---|---|---|
| 1 — Fog vs nube (invocaciones, bytes, costo) | `exp1_fog_vs_nube.py` | `exp1_fog_vs_nube.csv` |
| 2 — Latencia fog frente a nube | `exp2_latencia.py` | `exp2_latencia.csv` |
| 3 — Calidad del filtro | `exp3_calidad_filtro.py` | `exp3_calidad_filtro.csv` |
| 4 — Corte de red de 60 s | `exp4_corte_red.py` + `proxy_corte.py` | `exp4_corte_red.csv` |
| 5a — Carga sobre el fog (1, 2 y 4 flujos) | `exp5a_carga_fog.py` | `exp5a_carga_fog.csv` |
| 5b — Ráfaga hacia la nube | `exp5b_rafaga_nube.py` | `exp5b_rafaga_nube.csv` |

`correr.py` es la base de todos: manda un video al fog o a la nube como si fuera la cámara del celular y guarda un CSV por frame. También sirve solo, para pruebas sueltas.

## Preparación (una vez)

1. Dependencias, con el entorno del fog o el que prefieras:
   ```
   pip install -r experiments/requirements.txt
   ```
2. **Los videos no están en el repo** (aparecen personas y el repo es público). Se comparten por Drive; hay que dejar en `experiments/videos/`:
   - `quieta.mp4`: escena fija, sin nadie (52 s).
   - `entra_sale.mp4`: una persona entra, sale y vuelve a entrar (26 s).
   - `varias.mp4`: dos personas que entran y salen en distintos momentos (71 s).

   Son verticales (720×1280). `videos/referencia.csv` sí está en el repo: lista los cambios reales de cada video (la verdad de referencia del Experimento 3).
3. El `.env` de la raíz con `AWS_EVENTS_URL`, `AWS_API_KEY` (key `fog`) y `AWS_API_KEY_LECTURA`. Para cargarlo:
   - PowerShell:
     ```powershell
     Get-Content .env | Where-Object { $_ -match '^(AWS_EVENTS_URL|AWS_API_KEY|AWS_API_KEY_LECTURA)=' } | ForEach-Object { $k,$v=$_ -split '=',2; Set-Item "env:$k" $v }
     ```
   - Bash: `set -a; source .env; set +a`
4. Los experimentos 1, 2, 4 y 5b usan AWS: hace falta el stack `fogcv-dev` desplegado con `inferir_nube` (Fase 6). El 5b también usa la AWS CLI con el perfil `fogcv`.

El fog se arranca como siempre (`cd fog_gateway; uvicorn main:app --host 0.0.0.0 --port 8000`). **Los experimentos 1 a 4 dependen del tiempo real** (el filtro usa segundos reales), así que cada uno manda los videos a 5 FPS sin acelerarlos.

## Cómo repetir cada experimento

Todos desde la raíz del repo. `$BASE` es la `ApiUrl` del stack (la `AWS_EVENTS_URL` sin `/events`).

### Exp. 3 — Calidad del filtro (~5 min)

Compara los eventos del fog con `videos/referencia.csv`. Dos versiones:

```
python experiments/exp3_calidad_filtro.py --version fog
```
Después, reiniciar el fog con `STABILITY_FRAMES=1` (sin filtro de estabilidad, es la simulación del prototipo) y:
```
python experiments/exp3_calidad_filtro.py --version prototipo
```
Reglas: se ignoran los latidos, los eventos de los primeros 2 s (estado inicial) y los cambios de los últimos 2 s del video; un cambio cuenta como detectado si hay un evento a ±2 s.

### Exp. 2 — Latencia (~8 min)

```
python experiments/exp2_latencia.py --nube-url $BASE
```
Manda los 3 videos a 5 FPS al fog y luego a `POST /infer` de la nube. La media y el p95 excluyen los arranques en frío, que se cuentan aparte (`arranques_en_frio`). Se mide desde la misma laptop del fog, así que no incluye el salto Wi‑Fi del celular.

### Exp. 1 — Fog vs nube (~15 min)

Tres modos, con el fog reiniciado antes de cada uno para que sus contadores partan de cero:
```
python experiments/exp1_fog_vs_nube.py --modo fog
# reiniciar el fog con FORWARD_ALL=1
python experiments/exp1_fog_vs_nube.py --modo reenviar_todo
# reiniciar el fog normal
python experiments/exp1_fog_vs_nube.py --modo nube --nube-url $BASE
```
`costo_usd_hora` es una **estimación**: lo medido se escala a una hora de video a 5 FPS y se multiplica por los precios públicos de us-east-1 que están al inicio del script. No incluye guardar cada frame como evento en el modo `nube` (el paso opcional de la Fase 6 que no se hizo).

### Exp. 4 — Corte de red de 60 s (~6 min)

Sin permisos de administrador no se puede usar el firewall, así que el corte se simula con un proxy local (`proxy_corte.py`) por el que el fog manda todo su tráfico hacia AWS. Mientras exista el archivo bandera, el proxy rechaza las conexiones.

1. En una ventana: `python experiments/proxy_corte.py`
2. En otra, arrancar el fog con el proxy:
   ```powershell
   $env:HTTPS_PROXY="http://127.0.0.1:8899"; $env:NO_PROXY="localhost,127.0.0.1"
   cd fog_gateway; uvicorn main:app --host 0.0.0.0 --port 8000
   ```
3. En una tercera, con `AWS_EVENTS_URL` y `AWS_API_KEY_LECTURA` cargados:
   ```
   python experiments/exp4_corte_red.py --corridas 3
   ```
4. Al terminar, cerrar el proxy y arrancar el fog sin `HTTPS_PROXY`.

Es un rechazo inmediato de la conexión, no paquetes que se pierden en silencio. Los eventos perdidos se cuentan comparando lo que el fog generó con lo que `GET /events` devuelve para ese `device_id`.

### Exp. 5a — Carga sobre el fog (~4 min)

```
python experiments/exp5a_carga_fog.py
```
Manda `varias` con 1, 2 y 4 flujos a la vez (5 FPS cada uno, con `device_id` distintos). `fps_atendidos` suma todos los flujos.

### Exp. 5b — Ráfaga hacia la nube (~15 min)

**Avisar antes al grupo:** puede saltar la alarma `fogcv-dev-dlq-con-mensajes` y llegar un correo. Los eventos llevan `device_id` que empieza con `exp5b-`.
```
python experiments/exp5b_rafaga_nube.py
```
Sube la carga por escalones de 1, 5, 10 y 20 nodos simulados durante 60 s cada uno, directo a `POST /events` con la key `fog`, y lee de CloudWatch la cola SQS, las Lambdas rechazadas y la DLQ. Si la cola pasa de 3 000 mensajes no sube más la carga.

## Resultados de la corrida del 06/12/2026

| Experimento | Resultado |
|---|---|
| 1 | Con los mismos 748 frames: fog 16 invocaciones y 110 KB (≈ USD 0,006/h); reenviar todo 748 y 4,4 MB (≈ USD 0,27/h); solo nube 748 y 23,7 MB (≈ USD 0,16/h). |
| 2 | Fog: media 32,3 ms, p95 36,3 ms (748 muestras). Nube: media 300,6 ms, p95 317,3 ms (747 muestras) y 1 arranque en frío de 1 829 ms. |
| 3 | Con 12 cambios reales: prototipo 6,44 eventos/min, 1 perdido y 5 falsos; fog 5,23 eventos/min, 1 perdido y 2 falsos. |
| 4 | 3 corridas de 60 s sin internet: 11 eventos encolados en cada una, 0 perdidos, resincronización de 31 a 54 s. |
| 5a | 1, 2 y 4 flujos: el fog atiende todos los FPS pedidos (5, 10 y 20), con latencia media de 38, 44 y 66 ms. |
| 5b | La API (plan `fog`: 20 peticiones/s, ráfagas de 40) rechaza con 429 lo que pasa de ~25 eventos/s. La cola llegó a 22 mensajes, y hubo 0 Lambdas rechazadas y 0 mensajes en la DLQ. |

Límites de los resultados:
- Los 3 videos son de una sola habitación, con cámara fija, 149 s y 12 cambios reales. La diferencia entre `prototipo` y `fog` del Exp. 3 es una simulación (`STABILITY_FRAMES=1`), no los datos del 30/11 (un evento cada ~4,2 s con el celular en vivo).
- Las latencias se midieron desde la laptop del fog, no desde el celular.
- No se llegó a saturar el fog (Exp. 5a) ni la cola o las Lambdas (Exp. 5b).
