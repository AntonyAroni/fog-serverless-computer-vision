# Panel web (Fase 8)

Sitio estático (HTML + JS, sin frameworks ni compilación) que muestra el sistema trabajando. Se publica en el bucket `panel` del stack y lee la API con la key `lectura`.

| Vista | Qué muestra | Datos |
|---|---|---|
| **Arquitectura** (portada) | El recorrido celular → fog → API Gateway → SQS → Lambda → DynamoDB, con números vivos y la ruta de cada evento nuevo iluminada. Arriba, el ahorro del fog | `GET /events`, `GET /nodes` |
| **En vivo** | Eventos con foto y filtros por cámara, nodo y clase | `GET /events` |
| **Nodos fog** | Estado y métricas de cada laptop | `GET /nodes` |
| **Alertas** | Reglas de `reglas.json` y alertas recientes | `reglas.json`, `GET /events?alert=1` |
| **Fog vs nube** | Ahorro en vivo y resultados de los experimentos | `GET /nodes`, CSV de `experiments/resultados/` |

## Cómo funciona

- **Configuración:** `config.js` define `window.FOGCV` con la URL de la API y la key `lectura`. **No va al repo** (está en `.gitignore`): `infra/publicar-panel` lo genera al publicar. `config.ejemplo.js` muestra su forma.
- **Refresco:** cada 10 s pide `GET /nodes` y `GET /events` (2 peticiones), sea cual sea la vista. Se pausa con la pestaña oculta y tras una hora sin tocar el panel, porque la key `lectura` tiene 20 000 peticiones al día compartidas con la app.
- **Ventana:** al abrir, carga los eventos de las últimas 24 h (hasta 1000); después solo pide los más nuevos.
- **Alertas:** si llega un evento con `alert` = `"1"`, aparece un aviso en cualquier vista.
- **Retrasos:** si un evento llega más de 30 s después de su `timestamp`, el panel indica que estuvo en la cola del fog (por ejemplo, tras un corte de red).
- **Seguridad:** todo dato de la API entra al DOM como texto, nunca como HTML. La key `lectura` se ve en el navegador: es un riesgo aceptado en el plan, porque solo lee y tiene límites bajos.

## Archivos

```
panel/
  index.html          cabecera, pestañas y contenedor de la vista
  config.ejemplo.js   forma de config.js (el real se genera al publicar)
  css/panel.css       colores por rol, claro y oscuro
  js/main.js          vistas por #hash, refresco, estado de la conexión, avisos y tema
  js/api.js           cliente de la API (GET /events, GET /nodes)
  js/datos.js         estado compartido: eventos de 24 h, nodos y ahorro del fog
  js/util.js          DOM seguro, tiempos ("hace 5 s") y formatos
  js/componentes.js   piezas comunes: indicadores, insignias de estado, tarjeta de evento con foto
  js/vistas/          una vista por archivo
```

## Formato de los resultados (Fase 9)

Cada experimento guarda un CSV en `experiments/resultados/`. Al publicar, el panel los copia y los grafica en la vista **Fog vs nube**. Mientras no haya ninguno, la vista dice "Sin resultados todavía".

**Reglas del CSV:**

- UTF-8, separado por comas. La primera fila trae los nombres de las columnas, en `snake_case`.
- El nombre del archivo solo lleva letras, números, `.`, `-` y `_`. Si lleva otra cosa, no se publica.
- Una fila por cada cosa comparada. La **primera columna** dice qué es: el modo, la ruta, la versión, el número de flujos...
- Las demás columnas son **números**: con punto decimal, sin separador de miles y sin la unidad dentro del valor. La unidad va al final del nombre de la columna:
  - `_ms` milisegundos;
  - `_s` segundos;
  - `_pct` porcentaje;
  - `usd` en el nombre: dólares;
  - si empieza con `bytes`, el panel lo muestra en KB o MB.
- **Qué grafica el panel:**
  - una gráfica de barras por cada columna numérica, todas con el eje desde 0, y la tabla completa debajo;
  - una columna con texto solo aparece en la tabla;
  - una columna con algún valor negativo tampoco se grafica.
- **Colores**, los mismos de todo el panel:
  - la fila `fog` va en azul;
  - la fila `nube` va en naranja;
  - las demás filas son la referencia y van en gris;
  - si no hay ni `fog` ni `nube`, todas van en azul.

**Archivos que el panel ya conoce** (les pone título y elige qué columnas graficar):

| Archivo | Primera columna | Demás columnas |
|---|---|---|
| `exp1_fog_vs_nube.csv` | `modo`: `fog`, `reenviar_todo`, `nube` | `frames`, `invocaciones`, `bytes_subidos`, `costo_usd_hora` (grafica las tres últimas) |
| `exp2_latencia.csv` | `ruta`: `fog`, `nube` | `media_ms`, `p95_ms`, `n`, `arranques_en_frio` (grafica `media_ms` y `p95_ms`) |
| `exp3_calidad_filtro.csv` | `version`: `prototipo`, `fog` | `eventos_por_minuto`, `cambios_reales`, `cambios_perdidos` |
| `exp4_corte_red.csv` | `corrida`: `1`, `2`, `3`... | `duracion_corte_s`, `eventos_encolados`, `eventos_perdidos`, `resincronizacion_s` |
| `exp5a_carga_fog.csv` | `flujos`: `1`, `2`, `4` | `fps_atendidos`, `latencia_media_ms`, `latencia_p95_ms` |
| `exp5b_rafaga_nube.csv` | `nodos` | `mensajes_max_cola`, `lambdas_rechazadas`, `mensajes_dlq` |

Un CSV que no está en la tabla pero sigue las reglas también se muestra, con el nombre del archivo como título.

Forma del primero (los valores son de ejemplo, no mediciones):

```csv
modo,frames,invocaciones,bytes_subidos,costo_usd_hora
fog,1800,50,1300000,0.0004
reenviar_todo,1800,1800,4100000,0.012
nube,1800,1800,72000000,0.038
```

## Publicar

Se publica solo: al fusionar en `develop` un PR que toca `panel/`, GitHub Actions corre `infra/desplegar.sh dev`, que al final llama a `infra/publicar-panel.sh dev`. Para publicarlo a mano, ver [`infra/README.md`](../infra/README.md#publicar-el-panel).

Al publicar se agregan al sitio `config.js`, `reglas.json` (copia de `cloud_aws/`) y `resultados/` (copia de `experiments/resultados/`). La dirección es la salida `PanelUrl` del stack.

El sitio web de S3 solo sirve por `http://`, sin HTTPS. El navegador lo marca como "No seguro" y, si tiene activado *usar siempre conexiones seguras*, muestra un aviso antes de abrirlo: hay que elegir continuar al sitio. Las llamadas a la API y las fotos sí van por HTTPS.

## Probar en local

1. Crear `panel/config.js` a partir de `config.ejemplo.js`:
   - `apiUrl`: la salida `ApiUrl` del stack (`aws cloudformation describe-stacks --stack-name fogcv-dev --query "Stacks[0].Outputs" --profile fogcv`);
   - `apiKey`: `bash infra/obtener-api-key.sh dev lectura`.
2. Para la vista Alertas, copiar `cloud_aws/reglas.json` a `panel/reglas.json` (está en `.gitignore`).
3. Servir la carpeta (los módulos de JS no cargan desde `file://`):
   ```bash
   python -m http.server 8080 --directory panel
   ```
4. Abrir http://localhost:8080.

Otra opción: `bash infra/publicar-panel.sh dev --dryrun` arma el sitio completo en `infra/.build/panel-dev/` sin subir nada, y se sirve esa carpeta.
