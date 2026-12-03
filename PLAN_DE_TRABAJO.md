# Plan de trabajo — Fog + Serverless para visión por computadora

Documento guía del grupo. Cada fase tiene un responsable; cada tarea es un checkbox que se marca (`- [x]`) **en el mismo pull request** que la completa.

> Propuesta completa (arquitectura, justificación, experimentos): ver el documento compartido de arquitectura.

---

## Índice

1. [Arquitectura en una mirada](#1-arquitectura-en-una-mirada)
2. [Reglas del equipo](#2-reglas-del-equipo)
3. [Fases y responsables](#3-fases-y-responsables)
4. [Fase 0 — Base común (todos)](#fase-0--base-común-todos)
5. [Fase 1 — Infraestructura y CI/CD (Usuario 1)](#fase-1--infraestructura-y-cicd-usuario-1)
6. [Fase 2 — Backend serverless (Usuario 2)](#fase-2--backend-serverless-usuario-2)
7. [Fase 3 — Nodo fog (Usuario 3)](#fase-3--nodo-fog-usuario-3)
8. [Fase 4 — App Android (Usuario 4)](#fase-4--app-android-usuario-4)
9. [Fase 5 — Panel web y experimentos (Usuario 5)](#fase-5--panel-web-y-experimentos-usuario-5)
10. [Fase 6 — Integración, informe y demo (todos)](#fase-6--integración-informe-y-demo-todos)
11. [Contrato de la API](#contrato-de-la-api)

---

## 1. Arquitectura en una mirada

```mermaid
flowchart LR
  subgraph Sitio["Sitio (red local)"]
    CEL[Celular<br/>CameraX] -- frame JPEG --> FOG[Laptop fog<br/>YOLOv8n + filtro + cola SQLite]
    FOG -- cajas --> CEL
  end
  subgraph AWS["AWS Learner Lab · us-east-1"]
    APIGW[API Gateway<br/>API key]
    SQS[SQS eventos<br/>+ DLQ]
    LEV[Lambda<br/>procesar-eventos]
    LCO[Lambda<br/>consultas]
    LSN[Lambda<br/>snapshot-url]
    DDB[(DynamoDB<br/>fog_detections)]
    SNS[SNS alertas]
    S3[(S3 snapshots)]
    WEB[S3 panel web]
  end
  FOG -- eventos JSON --> APIGW --> SQS --> LEV --> DDB
  LEV -- regla cumplida --> SNS -- correo --> SUP[Supervisor]
  FOG -- pide URL --> APIGW --> LSN
  FOG -- sube foto --> S3
  APP[App Android] -- consultas --> APIGW --> LCO --> DDB
  PANEL[Panel web] -- consultas --> APIGW
  PANEL --- WEB
```

| Capa | Hace | No hace |
|---|---|---|
| Edge (celular) | Captura, comprime, dibuja cajas | No detecta |
| Fog (laptop) | Detecta con YOLO, filtra, encola, sube fotos | No guarda historial |
| Cloud (AWS) | Encola, guarda, avisa, responde consultas | Nunca recibe video |

---

## 2. Reglas del equipo

### Ramas

| Rama | Uso | Quién escribe |
|---|---|---|
| `main` | Producción (lo que se presenta) | Solo Usuario 1, desde `develop` |
| `develop` | Integración | Todos, por pull request |
| `feature/<capa>-<tema>` | Trabajo diario, ej. `feature/fog-sqlite-queue` | Su dueño |
| `fix/<capa>-<tema>` | Error encontrado en `develop` | Quien lo encuentre |
| `hotfix/<tema>` | Error urgente en `main` | Usuario 1 |

Capas válidas: `edge`, `fog`, `cloud`, `infra`, `panel`, `docs`, `exp`.

### Flujo de un cambio

```bash
git switch develop && git pull
git switch -c feature/fog-sqlite-queue
# ... trabajar ...
git add -A && git commit -m "feat(fog): cola SQLite con reintento"
git push -u origin feature/fog-sqlite-queue
# abrir PR hacia develop en GitHub
```

1. PR **siempre hacia `develop`**, nunca a `main`.
2. CI en verde (lint + tests + validación de infraestructura) es obligatorio.
3. Mínimo **1 aprobación** de otro integrante; si toca `infra/`, aprueba Usuario 1.
4. Se fusiona con **squash** y se borra la rama.
5. En el mismo PR se marcan los checkboxes de este archivo.

### Commits

Formato `tipo(capa): descripción en minúsculas`, como ya usa el repo:
`feat(cloud): lambda consultas`, `fix(fog): no bloquear /infer`, `docs(exp): resultados fase 5`.

### Paso a producción

1. Usuario 1 abre PR `develop → main`.
2. El grupo hace la prueba completa en `dev` (checklist de la Fase 6).
3. Se fusiona y se etiqueta: `git tag v0.1 && git push --tags`.
4. Usuario 1 despliega `prod`. Antes de la presentación final, `main` se congela: solo `hotfix/`.

### Prohibido

- Subir credenciales, URLs de API, API keys o números de cuenta (van en `.env`, que está en `.gitignore`).
- Push directo a `main` o `develop`.
- Crear recursos AWS a mano en la consola (todo va en la plantilla de infraestructura).

---

## 3. Fases y responsables

| Fase | Responsable | Depende de | Se puede empezar |
|---|---|---|---|
| 0 — Base común | Todos | — | Ya |
| 1 — Infraestructura y CI/CD | Usuario 1 | Fase 0 | Tras Fase 0 |
| 2 — Backend serverless | Usuario 2 | Fase 0 (contrato) | En paralelo con 1 |
| 3 — Nodo fog | Usuario 3 | Fase 0 (contrato) | En paralelo con 1 |
| 4 — App Android | Usuario 4 | Fase 0 (contrato) | En paralelo con 1 |
| 5 — Panel y experimentos | Usuario 5 | Fase 0 (contrato) | En paralelo con 1 |
| 6 — Integración y demo | Todos | Fases 1–5 | Al final |

Las fases 1 a 5 avanzan **en paralelo** gracias al contrato de la API: cada uno trabaja con datos de ejemplo hasta que la nube esté lista.

Estado general (marcar cuando la fase completa esté en `develop`):

- [ ] Fase 0 — Base común
- [ ] Fase 1 — Infraestructura y CI/CD
- [ ] Fase 2 — Backend serverless
- [ ] Fase 3 — Nodo fog
- [ ] Fase 4 — App Android
- [ ] Fase 5 — Panel web y experimentos
- [ ] Fase 6 — Integración, informe y demo

---

## Fase 0 — Base común (todos)

**Objetivo:** que nadie bloquee a nadie.

- [ ] Decidir herramienta de infraestructura: **Terraform** o **AWS SAM/CloudFormation** (ver nota al final de la fase)
- [ ] Crear rama `develop` desde `main` y proteger ambas en GitHub (sin push directo, PR con 1 aprobación, CI obligatorio)
- [ ] Agregar `CODEOWNERS` (dueño de cada carpeta)
- [ ] Quitar del repo la URL de la API, el número de cuenta y las rutas `/home/antony/...` de los README
- [ ] Crear `.env.example` con las variables necesarias (sin valores reales)
- [ ] Escribir y aprobar `docs/api.md` con el [contrato de la API](#contrato-de-la-api) (Usuario 1 + Usuario 2)
- [ ] Crear `docs/ejemplos/evento.json` con un evento de ejemplo para que todos prueben sin AWS
- [ ] Cada integrante clona, crea su `feature/` y confirma que corre su parte en local

**Hecho cuando:** `develop` protegida, contrato aprobado y nadie tiene secretos en el repo.

> **Terraform vs SAM/CloudFormation.** Ambos sirven. SAM (que es CloudFormation) encaja mejor con un proyecto 100 % serverless en AWS: el estado lo guarda AWS (no hay bucket de estado ni bloqueos que compartir entre 5 personas), `sam local invoke` prueba las Lambdas en la laptop y el stack se ve en la consola para la evaluación. Terraform es más legible, sirve para cualquier nube y muestra un `plan` antes de aplicar, pero exige gestionar el estado remoto y las credenciales del Learner Lab vencen cada ~4 h. Decidir uno y no mezclar.

---

## Fase 1 — Infraestructura y CI/CD (Usuario 1)

**Objetivo:** que todo lo de AWS se cree y destruya con un comando.

Carpeta: `infra/` y `.github/workflows/`

- [ ] Plantilla base con región `us-east-1`, prefijo por ambiente (`fogcv-dev-`, `fogcv-prod-`) y etiquetas `proyecto` y `env`
- [ ] Usar el rol existente `LabRole` para todas las Lambdas (el Learner Lab no permite crear roles)
- [ ] DynamoDB `fog_detections`: PK `device_id`, SK `timestamp`, modo bajo demanda, TTL `expires_at`
- [ ] GSI `label-timestamp`, `fog_node_id-timestamp`, `alert-timestamp`
- [ ] SQS `eventos` (visibilidad 60 s) + `eventos-dlq` (3 intentos)
- [ ] SNS `alertas` + suscripción por correo
- [ ] S3 `snapshots` (privado, regla de borrado a 30 días) y S3 `panel` (web estática)
- [ ] API Gateway HTTP API con API key / authorizer
- [ ] Ruta `POST /events` integrada directo con SQS
- [ ] Rutas `GET /events`, `GET /nodes`, `POST /snapshots/url` hacia sus Lambdas
- [ ] API key guardada en SSM Parameter Store
- [ ] Alarma de CloudWatch si la DLQ tiene mensajes
- [ ] Ambientes `dev` y `prod` con el mismo código y distintos parámetros
- [ ] Script `scripts/credenciales.ps1` / `.sh` para refrescar credenciales del Learner Lab
- [ ] Workflow CI en cada PR: lint (ruff), pytest, validación de la plantilla (`terraform validate`/`plan` o `sam validate`/`cfn-lint`)
- [ ] `infra/README.md` con cómo desplegar y destruir

**Hecho cuando:** un integrante nuevo despliega `dev` desde cero siguiendo el README y el CI corre en cada PR.

---

## Fase 2 — Backend serverless (Usuario 2)

**Objetivo:** recibir, guardar, alertar y responder.

Carpeta: `cloud_aws/`

- [ ] Separar en tres funciones: `procesar_eventos/`, `consultas/`, `snapshot_url/`
- [ ] `procesar_eventos`: leer lotes de SQS, validar cada evento, guardar en DynamoDB
- [ ] Reportar fallos por mensaje (`batchItemFailures`) para que solo reintente el que falló
- [ ] Reglas de alerta en `cloud_aws/reglas.json` (ej. `person` entre 22:00 y 06:00) → publicar en SNS y marcar `alert`
- [ ] Calcular `expires_at` (30 días) en cada evento
- [ ] `consultas`: `GET /events?device_id=&label=&fog_node_id=&desde=&hasta=&limit=` usando el índice correcto (nunca `Scan`)
- [ ] `consultas`: `GET /nodes` con el último evento de cada nodo fog
- [ ] Validar parámetros: `limit` no numérico → 400, no 500
- [ ] `snapshot_url`: devolver URL prefirmada `PUT` de S3 válida 5 minutos y la `s3_key`
- [ ] Verificar la API key en cada función
- [ ] Tests con pytest + moto para las tres funciones (sin AWS real)
- [ ] Actualizar `docs/api.md` si cambia algo del contrato (y avisar al grupo)

**Hecho cuando:** los tests pasan en CI y, desplegado en `dev`, un evento enviado con `curl` aparece en DynamoDB y dispara el correo si cumple una regla.

---

## Fase 3 — Nodo fog (Usuario 3)

**Objetivo:** que el fog no bloquee, no pierda eventos y mida bien.

Carpeta: `fog_gateway/`

- [ ] `/infer` deja de bloquear: declarar como `def` o usar `run_in_threadpool`
- [ ] El envío a AWS pasa a una tarea de fondo (no dentro de la petición de la cámara)
- [ ] Cola persistente en SQLite (`cola.db`) que sobreviva reinicios
- [ ] Reintento en segundo plano con backoff exponencial
- [ ] Eventos con respuesta 4xx van a una tabla `descartados` (no bloquean la cola)
- [ ] Filtro: un cambio cuenta solo si se mantiene **3 frames seguidos** (o usar `model.track()`)
- [ ] Revisar `CONF_THRESHOLD` y `LOW_CONF_MAX` para no enviar eventos de baja confianza cada 4 s
- [ ] Métricas separadas: enviados, fallidos, pendientes, descartados; los fallidos ya no cuentan como "evitados"
- [ ] Agregar `fog_node_id` (variable `FOG_NODE_ID`) a cada evento y a `/metrics`
- [ ] Subir miniatura del evento: pedir URL a `/snapshots/url` y hacer `PUT` a S3; guardar `s3_key` en el evento
- [ ] Flag `FORWARD_ALL=1` que envía todos los frames (modo "solo nube" para el experimento)
- [ ] Anunciar el nodo por mDNS (`_fogcv._tcp`) para que la app lo encuentre sola
- [ ] Usar GPU si existe (CUDA) y ONNX en CPU si no
- [ ] `Dockerfile` y `docker-compose.yml` del nodo
- [ ] Tests unitarios del filtro y de la cola (sin cámara ni AWS)
- [ ] Fijar versiones en `requirements.txt`

**Hecho cuando:** con internet cortado 60 s no se pierde ningún evento, y dos laptops con distinto `FOG_NODE_ID` envían a la misma tabla.

---

## Fase 4 — App Android (Usuario 4)

**Objetivo:** pasar de una demo a una app de cuatro pantallas.

Carpeta: `edge_android/`

- [ ] Navegación inferior con 4 pantallas: Cámara, Historial, Alertas, Ajustes
- [ ] **Cámara:** lo actual + estado del nodo (conectado, latencia) + botón de captura manual
- [ ] **Historial:** lista de eventos de esta cámara desde `GET /events?device_id=`, con foto y filtros por fecha y clase
- [ ] **Alertas:** eventos con `alert`, consultados cada pocos segundos con la app abierta
- [ ] **Ajustes:** nombre de la cámara (`device_id`), nodo fog, FPS, calidad JPEG, guardados con DataStore
- [ ] Descubrir el nodo fog por mDNS (NsdManager); escribir la IP a mano solo si falla
- [ ] **Modo sin fog:** si el nodo no responde, avisar y enviar a la nube directo
- [ ] API key y URL de la API fuera del código (`local.properties` / `BuildConfig`)
- [ ] Corregir: FPS del README coincide con el código; quitar `deviceId` fijo
- [ ] Probar en al menos 2 celulares distintos

**Hecho cuando:** la app encuentra sola la laptop, muestra el historial con fotos y cambia a modo sin fog al apagar el nodo.

---

## Fase 5 — Panel web y experimentos (Usuario 5)

**Objetivo:** mostrar el sistema funcionando y medirlo.

Carpetas: `panel/` y `experiments/`

**Panel web**

- [ ] Vista **En vivo:** eventos con foto, filtros por cámara, nodo y clase, actualización automática
- [ ] Vista **Nodos fog:** estado de cada nodo (último evento, en línea o no)
- [ ] Vista **Fog vs nube:** gráficas del experimento
- [ ] Vista **Alertas:** reglas configuradas y alertas recientes
- [ ] Desplegado en el bucket S3 `panel` (la URL de la API sale de un `config.js` generado)

**Experimentos**

- [ ] Grabar 3 videos de prueba: escena quieta, persona que entra y sale, varias personas
- [ ] Script `experiments/correr.py` que envía un video al fog como si fuera la cámara
- [ ] Experimento 1: fog vs solo nube (`FORWARD_ALL`) → invocaciones, bytes, costo estimado
- [ ] Experimento 2: latencia edge→fog y edge→nube (media y p95)
- [ ] Experimento 3: calidad del filtro → eventos por minuto y cambios perdidos
- [ ] Experimento 4: corte de red de 60 s → eventos encolados, perdidos (meta 0), tiempo de resincronización
- [ ] Experimento 5: ráfaga de varios nodos → tamaño de la cola SQS en CloudWatch
- [ ] Exportar resultados a CSV en `experiments/resultados/` y generar las gráficas

**Hecho cuando:** el panel muestra eventos reales de `dev` y hay CSV + gráficas de los 5 experimentos.

---

## Fase 6 — Integración, informe y demo (todos)

**Prueba de punta a punta en `dev`** (antes de cada paso a `main`):

- [ ] Celular → fog → SQS → DynamoDB: el evento aparece en el panel
- [ ] La foto del evento se ve en el panel y en la app
- [ ] Una regla de alerta manda el correo
- [ ] Con internet cortado, el fog encola y luego resincroniza sin pérdidas
- [ ] Dos nodos fog distintos aparecen en la vista de nodos
- [ ] La app pasa a modo sin fog al apagar la laptop

**Producción y entrega**

- [ ] PR `develop → main` aprobado y etiqueta `v1.0`
- [ ] `prod` desplegado y panel accesible
- [ ] README principal actualizado: arquitectura, cómo correr cada parte, resultados
- [ ] Nota de licencia (Ultralytics es AGPL-3.0) en el README
- [ ] Informe en LaTeX: arquitectura, decisiones, experimentos, conclusiones (cada uno escribe la sección de su fase)
- [ ] Diapositivas y ensayo de la demo
- [ ] Destruir `dev` después de la presentación

---

## Contrato de la API

Todas las rutas requieren el header `x-api-key`.

| Método y ruta | Quién la usa | Destino | Respuesta |
|---|---|---|---|
| `POST /events` | Nodo fog | SQS | `202` encolado |
| `GET /events` | App, panel | Lambda `consultas` | `200` lista |
| `GET /nodes` | Panel | Lambda `consultas` | `200` lista |
| `POST /snapshots/url` | Nodo fog | Lambda `snapshot_url` | `200` `{url, s3_key}` |

### Evento (`POST /events`)

```json
{
  "device_id": "cam-aqp-01",
  "fog_node_id": "fog-usuario3",
  "timestamp": "2026-12-02T21:15:03.120Z",
  "event_type": "new_detection",
  "label": "person",
  "confidence": 0.91,
  "count": 1,
  "bbox": [112.0, 40.5, 388.2, 470.0],
  "counts": {"person": 1},
  "fog_latency_ms": 38.4,
  "edge_latency_ms": 12.1,
  "s3_key": "snapshots/cam-aqp-01/2026-12-02T21-15-03.jpg"
}
```

`event_type`: `new_detection`, `state_change`, `scene_cleared`, `low_confidence`, `heartbeat`.
La nube agrega `alert` (si cumple una regla) y `expires_at`.

### Consulta (`GET /events`)

Parámetros opcionales: `device_id`, `fog_node_id`, `label`, `desde`, `hasta` (ISO-8601), `limit` (1–100, por defecto 20).

```json
{ "count": 2, "items": [ { "device_id": "cam-aqp-01", "label": "person", "...": "..." } ], "next": null }
```
