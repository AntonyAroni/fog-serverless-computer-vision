# Plan de trabajo — Fog + Serverless para visión por computadora

Documento guía del grupo. Se trabaja **una fase tras otra**: quien termina una fase la deja verificada y anotada, para que cualquier otro integrante tome la siguiente sin tener que preguntar nada.

> Base: *Propuesta de arquitectura — Fog + Serverless para visión por computadora* (30/11/2026). Este plan la sigue, con los ajustes de la sección [Decisiones tomadas](#2-decisiones-tomadas), que salen de revisar el repo y la cuenta AWS real el 03/12/2026.

---

## Índice

0. [Estado actual](#0-estado-actual)
1. [Cómo usar este plan](#1-cómo-usar-este-plan)
2. [Decisiones tomadas](#2-decisiones-tomadas)
3. [Arquitectura](#3-arquitectura)
4. [Situación de partida](#4-situación-de-partida)
5. [Reglas del equipo](#5-reglas-del-equipo)
6. Fases
   - [Fase 0 — Preparación de la cuenta y el repo](#fase-0--preparación-de-la-cuenta-y-el-repo)
   - [Fase 1 — Cimientos en AWS y CI/CD](#fase-1--cimientos-en-aws-y-cicd)
   - [Fase 2 — Recepción de eventos](#fase-2--recepción-de-eventos)
   - [Fase 3 — Consultas y fotos](#fase-3--consultas-y-fotos)
   - [Fase 4 — Nodo fog robusto](#fase-4--nodo-fog-robusto)
   - [Fase 5 — Migración y baja del prototipo](#fase-5--migración-y-baja-del-prototipo)
   - [Fase 6 — Línea base en la nube](#fase-6--línea-base-en-la-nube)
   - [Fase 7 — App Android](#fase-7--app-android)
   - [Fase 8 — Panel web](#fase-8--panel-web)
   - [Fase 9 — Experimentos](#fase-9--experimentos)
   - [Fase 10 — Cierre y demo](#fase-10--cierre-y-demo)
7. [Riesgos](#riesgos)
8. [Anexo A — Contrato de la API](#anexo-a--contrato-de-la-api)

---

## 0. Estado actual

> Se actualiza en cada pull request que empieza o cierra una fase.

| | |
|---|---|
| **Fase en curso** | Fase 0 — Preparación de la cuenta y el repo |
| **Responsable** | _(por asignar)_ |
| **Última actualización** | 2026-12-03 |
| **Bloqueos** | Ninguno |
| **Fecha de entrega** | _(por definir; cuando se sepa, repartir las fechas objetivo de la tabla de abajo)_ |

| Fase | Estado | Responsable | Fecha objetivo | PR |
|---|---|---|---|---|
| 0 — Preparación de la cuenta y el repo | ⬜ | | | |
| 1 — Cimientos en AWS y CI/CD | ⬜ | | | |
| 2 — Recepción de eventos | ⬜ | | | |
| 3 — Consultas y fotos | ⬜ | | | |
| 4 — Nodo fog robusto | ⬜ | | | |
| 5 — Migración y baja del prototipo | ⬜ | | | |
| 6 — Línea base en la nube | ⬜ | | | |
| 7 — App Android | ⬜ | | | |
| 8 — Panel web | ⬜ | | | |
| 9 — Experimentos | ⬜ | | | |
| 10 — Cierre y demo | ⬜ | | | |

Estados: ⬜ pendiente · 🟨 en curso · ✅ terminada (fusionada en `develop`).

---

## 1. Cómo usar este plan

1. Mira el [Estado actual](#0-estado-actual): la siguiente fase es la primera ⬜ cuyos requisitos ya están ✅.
2. Anótate como responsable y márcala 🟨 en el primer commit de tu rama.
3. Crea tu rama desde `develop`: `feature/<capa>-<tema>` (ver [Reglas](#5-reglas-del-equipo)).
4. Revisa los **Requisitos** de la fase. Si alguno no se cumple, no empieces: avisa al grupo.
5. Sigue los **Pasos** en orden y marca cada casilla (`- [x]`) en tu rama.
6. Corre la verificación de **Hecho cuando**. Si no pasa, la fase no está terminada.
7. Completa las **Notas de entrega**: qué quedó, cómo se prueba, nombres y salidas importantes, problemas conocidos.
8. Abre un pull request hacia `develop`. Con 1 aprobación se fusiona y la fase pasa a ✅.

**Dependencias.** El orden de la tabla es el recomendado. Si hay gente libre, una fase puede empezar en paralelo cuando sus requisitos están listos:

| Fase | Necesita |
|---|---|
| 0 | — |
| 1 | 0 |
| 2 | 1 |
| 3 | 2 |
| 4 | 0 para el trabajo local; 3 para probar contra la nube nueva |
| 5 | 4 |
| 6 | 2 |
| 7 | 3 y 4; el modo sin fog necesita 6 |
| 8 | 3 |
| 9 | 4, 6 y 8 |
| 10 | Todas |

---

## 2. Decisiones tomadas

| # | Decisión | Por qué | Estado |
|---|---|---|---|
| D1 | Se usa la **cuenta AWS del grupo** (`us-east-1`), no el AWS Academy Learner Lab | El prototipo ya está ahí y cada integrante tiene su usuario IAM. No existe `LabRole`, se pueden crear roles y las credenciales no vencen cada 4 h | Tomada |
| D2 | Infraestructura con **AWS CloudFormation** (plantillas YAML), desplegada con `aws cloudformation package` + `aws cloudformation deploy` | Decisión del grupo. AWS guarda el estado: no hay archivo de estado que compartir ni bloquear | Tomada |
| D3 | API Gateway de tipo **REST API**, no HTTP API | La REST API trae API keys, planes de uso con límites y validación del JSON. La HTTP API no tiene API keys y, con la integración directa a SQS, aceptaría cualquier cosa con `2xx` | Propuesta: confirmar en la Fase 0 |
| D4 | Un solo ambiente `dev` para trabajar. `prod` se crea con la misma plantilla solo para la demo final | Menos trabajo y menos consumo del límite de Lambda | Propuesta: confirmar en la Fase 0 |
| D5 | Inferencia en la nube **solo como línea base** (Fase 6): para los experimentos y el modo sin fog | Sin ella no hay comparación "fog vs nube" real. En operación normal el video no sale de la red local | Propuesta: confirmar en la Fase 0 |
| D6 | Las API keys viven en API Gateway y se obtienen con un script. No se usa SSM | CloudFormation no puede crear parámetros SSM cifrados | Propuesta: confirmar en la Fase 0 |
| D7 | Fechas en UTC con formato `YYYY-MM-DDTHH:MM:SS.sssZ`. Las reglas de alerta usan la hora de Perú (UTC−5 fijo) | `timestamp` es la clave de orden en DynamoDB: si se mezclan formatos se rompen el orden y los rangos | Propuesta: confirmar en la Fase 0 |
| D8 | El Experimento 5 tiene dos partes: carga sobre el fog (5a) y ráfaga hacia la nube (5b) | La propuesta medía el fog y el plan anterior medía la nube. Las dos mediciones sirven | Propuesta: confirmar en la Fase 0 |

Para cambiar una decisión: pull request que edite esta tabla y explique el motivo.

---

## 3. Arquitectura

```mermaid
flowchart LR
  subgraph Sitio["Red local"]
    CEL[Celular<br/>CameraX] -- frame JPEG --> FOG[Laptop fog<br/>YOLOv8n + filtro + cola SQLite]
    FOG -- cajas --> CEL
  end
  subgraph AWS["AWS · us-east-1 · CloudFormation"]
    API[API Gateway REST<br/>API keys + límites]
    SQS[SQS eventos<br/>+ DLQ]
    LEV[Lambda<br/>procesar_eventos]
    LCO[Lambda<br/>consultas]
    LSN[Lambda<br/>snapshot_url]
    LIN[Lambda<br/>inferir_nube<br/>solo línea base]
    DDB[(DynamoDB<br/>eventos + nodos)]
    SNS[SNS alertas]
    S3[(S3 snapshots)]
    WEB[S3 panel web]
  end
  FOG -- eventos JSON --> API --> SQS --> LEV --> DDB
  LEV -- regla cumplida --> SNS -- correo --> SUP[Supervisor]
  FOG -- pide URL --> API --> LSN
  FOG -- sube foto --> S3
  APP[App Android] -- consultas --> API --> LCO --> DDB
  PANEL[Panel web] -- consultas --> API
  PANEL --- WEB
  CEL -. modo sin fog .-> API -.-> LIN
```

| Capa | Hace | No hace |
|---|---|---|
| Edge (celular) | Captura, comprime y dibuja las cajas | No detecta |
| Fog (laptop) | Detecta con YOLO, filtra, encola, sube fotos y manda latidos con sus métricas | No guarda historial |
| Cloud (AWS) | Encola, guarda, avisa, responde consultas | No recibe video en operación normal (solo en modo sin fog y en los experimentos) |

---

## 4. Situación de partida

Revisión del 03/12/2026.

**Repo.** Prototipo funcional de las tres capas (commit `2b43d78`): app de una pantalla, fog con FastAPI + YOLOv8n con filtro y cola en memoria, y una sola Lambda.

**AWS (creado a mano el 29/11/2026).** Hoy existen estos recursos:
- La API `fog-serverless-api`: HTTP API sin autenticación, con dos rutas, `GET /events` y `POST /events`.
- La Lambda `fog-events-handler`, con su rol `fog-events-handler-role-*`.
- La tabla `fog_detections`, con 68 eventos de prueba.
- Un log group que nunca expira.

El código desplegado coincide con `cloud_aws/lambda_function.py`. Ninguno de estos recursos está en una plantilla.

**Uso real.** El sistema se usó un solo día (30/11): 66 eventos del celular y 0 errores. Llegó un evento cada ~4,2 s, casi todos `state_change` causados por el parpadeo de YOLO: el filtro deja pasar ruido.

**Límites y problemas de la cuenta.**
- **La cuenta admite solo 10 ejecuciones simultáneas de Lambda** (el valor habitual es 1000). Todas las Lambdas de todos los ambientes las comparten. Se pide un aumento en la Fase 0.
- Los 5 usuarios IAM son administradores, ninguno tiene MFA y no hay política de contraseñas ni presupuesto.
- La cuenta tiene créditos limitados. Cuando se acaben, los gastos se cobran a la tarjeta del dueño.
- La URL de la API del prototipo está en el historial del repo, que es público, y la API no tiene autenticación. Mientras siga viva se le pone un límite de peticiones (Fase 0); se da de baja en la Fase 5.

**Estrategia con lo que ya existe: construir al lado y luego apagar.** La nube nueva se crea con CloudFormation junto al prototipo, con otros nombres (`fogcv-dev-…`), así que no chocan. El prototipo sigue funcionando hasta la Fase 5, y recién entonces se borra.

No se adoptan los recursos viejos en CloudFormation porque casi todo cambia: la API pasa de HTTP a REST, la Lambda se divide en varias, cada función tiene su propio rol y la tabla necesita índices y TTL.

| Se aprovecha | Se reemplaza |
|---|---|
| Región `us-east-1` y diseño de la tabla (`device_id` + `timestamp`) | API, Lambda, rol y tabla del prototipo |
| La lógica de `cloud_aws/lambda_function.py`, como punto de partida de las Lambdas nuevas (Fase 2) | |
| El código del fog y de la app, que evolucionan; no se reescriben | |
| Los 68 eventos, que se exportan para el Experimento 3 (Fase 0) | |

---

## 5. Reglas del equipo

### Ramas

| Rama | Uso | Se despliega en |
|---|---|---|
| `main` | Lo que se presenta | Stack `fogcv-prod` (solo en la Fase 10) |
| `develop` | Integración | Stack `fogcv-dev`, automático al fusionar (desde la Fase 1) |
| `feature/<capa>-<tema>` | Trabajo de una fase, ej. `feature/fog-cola-sqlite` | Local |
| `fix/<capa>-<tema>` | Error encontrado en `develop` | Local |
| `hotfix/<tema>` | Error urgente en `main` | `fogcv-prod` tras revisión |

Capas válidas: `edge`, `fog`, `cloud`, `infra`, `panel`, `docs`, `exp`.

### Flujo de un cambio

```bash
git switch develop && git pull
git switch -c feature/fog-cola-sqlite
# ... trabajar, marcar casillas de este plan ...
git add -A && git commit -m "feat(fog): cola SQLite con reintento"
git push -u origin feature/fog-cola-sqlite
# abrir PR hacia develop en GitHub
```

1. PR **siempre hacia `develop`**, nunca a `main` (salvo `hotfix/`).
2. CI en verde (lint, tests y validación de plantillas) es obligatorio desde la Fase 1.
3. Mínimo **1 aprobación** de otro integrante.
4. Se fusiona con **squash** y se borra la rama.
5. En el mismo PR se marcan las casillas y se actualiza el [Estado actual](#0-estado-actual).

### Commits

Formato `tipo(capa): descripción en minúsculas`, como ya usa el repo: `feat(cloud): lambda consultas`, `fix(fog): no bloquear /infer`, `docs(exp): resultados experimento 2`.

### Nombres en AWS

- Stacks: `fogcv-bootstrap` (una sola vez), `fogcv-dev` y `fogcv-prod`.
- Recursos: prefijo `fogcv-<env>-`, con las etiquetas `proyecto=fogcv` y `env=<env>`.
- Perfil local de la CLI: `fogcv`.

### Prohibido

- Subir al repo credenciales, URLs de la API, API keys o el número de cuenta. Van en `.env`, que está en `.gitignore`.
- Push directo a `main` o `develop`.
- Crear o modificar recursos AWS a mano en la consola: todo va en las plantillas de `infra/`. Las únicas excepciones son las cosas que CloudFormation no puede hacer:
  - activar MFA y la política de contraseñas;
  - pedir aumentos de cuota;
  - confirmar la suscripción de SNS por correo;
  - limitar las peticiones de la API del prototipo (Fase 0) y borrar sus recursos (Fase 5).

### Estructura del repo al terminar

```
infra/            bootstrap.yaml, template.yaml, scripts de despliegue
cloud_aws/        procesar_eventos/, consultas/, snapshot_url/, inferir_nube/, reglas.json, tests/
fog_gateway/      servidor fog, cola SQLite, tests/, Dockerfile
edge_android/     app Kotlin
panel/            sitio estático
experiments/      videos (fuera del repo), scripts, resultados/
docs/             api.md, ejemplos/, informe/
.github/workflows ci.yml, deploy-dev.yml
```

---

## Fase 0 — Preparación de la cuenta y el repo

**Objetivo:** cuenta segura, repo sin secretos y contrato acordado, para que nada bloquee a las fases siguientes.

**Requisitos:** ninguno.

**Cuenta AWS**

- [ ] Cada integrante activa MFA en su usuario IAM (consola → IAM → tu usuario → *Security credentials*)
- [ ] Política de contraseñas de la cuenta: mínimo 12 caracteres (`aws iam update-account-password-policy`)
- [ ] Revisar si los 5 usuarios necesitan ser administradores
- [ ] Pedir el aumento de ejecuciones simultáneas de Lambda a 1000 y anotar el número de caso en las Notas de entrega (puede tardar días):
  `aws service-quotas request-service-quota-increase --service-code lambda --quota-code L-B99A9384 --desired-value 1000 --profile fogcv`
- [ ] Cada integrante configura su perfil (`aws configure --profile fogcv`, región `us-east-1`) y lo verifica con `aws sts get-caller-identity --profile fogcv`
- [ ] Limitar las peticiones de la API del prototipo mientras siga viva, porque es pública y no tiene autenticación. Su id se obtiene con `aws apigatewayv2 get-apis --profile fogcv`:
  `aws apigatewayv2 update-stage --api-id <id> --stage-name '$default' --default-route-settings DetailedMetricsEnabled=true,ThrottlingBurstLimit=10,ThrottlingRateLimit=5 --profile fogcv`
- [ ] Exportar los eventos del prototipo para usarlos como "antes" en el Experimento 3:
  `mkdir -p experiments/linea_base && aws dynamodb scan --table-name fog_detections --profile fogcv --output json > experiments/linea_base/eventos_prototipo.json`
  Correrlo en Git Bash, Linux o macOS: en la PowerShell de Windows, `>` guarda el archivo en UTF-16

**Repo**

- [ ] El dueño del repo en GitHub agrega a los otros integrantes como colaboradores con permiso de escritura. Es el único que puede cambiar la configuración del repo: ramas protegidas, variables de GitHub Actions y colaboradores
- [ ] Crear `develop` desde `main`. El dueño del repo protege ambas ramas: sin push directo, PR con 1 aprobación y CI obligatorio cuando exista
- [ ] Quitar la URL de la API, el número de cuenta y las rutas `/home/antony/...` de los README, de `fog_gateway/config.py` y de `fog_gateway/test_local.py`
- [ ] Crear `.env.example`, sin valores reales, con `AWS_API_URL`, `AWS_API_KEY`, `FOG_NODE_ID`, `MODEL_PATH`, `CONF_THRESHOLD`, `LOW_CONF_MAX`, `DEBOUNCE_SECONDS`, `HEARTBEAT_SECONDS` y `FORWARD_ALL`
- [ ] Crear `docs/api.md` a partir del [Anexo A](#anexo-a--contrato-de-la-api) y `docs/ejemplos/evento.json`. Desde ahí, `docs/api.md` es la fuente oficial y el Anexo A se reemplaza por un enlace
- [ ] Confirmar o cambiar las decisiones D3–D8 en el mismo PR

**Hecho cuando:**
- los 5 usuarios tienen MFA;
- los 5 pueden subir ramas al repo;
- la solicitud de cuota está enviada;
- `develop` está protegida;
- `git grep -nE "execute-api|/home/antony" -- ":!PLAN_DE_TRABAJO.md"` no devuelve nada;
- `docs/api.md` está aprobado.

**Notas de entrega:** _(completar al cerrar la fase)_

---

## Fase 1 — Cimientos en AWS y CI/CD

**Objetivo:** que la base de la nube se cree y se destruya con un comando, y que GitHub despliegue `dev` solo.

**Requisitos:** Fase 0.

Carpetas: `infra/`, `.github/workflows/`

**Stack `fogcv-bootstrap`** (`infra/bootstrap.yaml`, se despliega una sola vez desde la CLI)

- [ ] Bucket de artefactos para `aws cloudformation package`
- [ ] Repositorio ECR `fogcv-inferir-nube` (lo usa la Fase 6)
- [ ] Presupuesto mensual con alerta por correo al 50 % y al 80 % (`AWS::Budgets::Budget`)
- [ ] Proveedor OIDC de GitHub y un rol de despliegue que solo este repo puede asumir, desde `develop` y `main`

**Stack de la aplicación** (`infra/template.yaml`, parámetro `Env` = `dev` | `prod`)

- [ ] Tabla de eventos `fogcv-<env>-eventos`: PK `device_id` (S), SK `timestamp` (S), modo bajo demanda, TTL en `expires_at`
- [ ] Índices secundarios (GSI):
  - `label-timestamp`
  - `fog_node_id-timestamp`
  - `alert-timestamp`: `alert` es texto y solo existe cuando hubo una alerta
  - `dia-timestamp`: `dia` = `YYYY-MM-DD`, para pedir "los últimos eventos" sin filtro
- [ ] Tabla de nodos `fogcv-<env>-nodos`: PK `fog_node_id`, guarda el último latido y las métricas de cada laptop
- [ ] Cola SQS `eventos` (visibilidad 60 s) + `eventos-dlq` con `maxReceiveCount` = 5. Con solo 10 ejecuciones simultáneas, 3 intentos mandarían a la DLQ eventos que Lambda rechazó por falta de capacidad
- [ ] SNS `alertas` con suscripción por correo (parámetro `CorreoAlertas`)
- [ ] Alarma de CloudWatch: si la DLQ tiene mensajes, avisa por SNS `alertas`
- [ ] Bucket S3 `snapshots` (privado, borra los objetos a los 30 días) y bucket S3 `panel` (web estática, con lectura pública solo en ese bucket)
- [ ] `Outputs` con los nombres y ARN que usarán las fases siguientes
- [ ] Parámetros que no son secretos en `infra/parametros/dev.json` y `prod.json`, dentro del repo. Los correos (alertas y presupuesto) no van al repo, porque es público: van en el `.env` de cada uno y en una variable de GitHub Actions
- [ ] Scripts `infra/desplegar.ps1` y `infra/desplegar.sh` (`package` + `deploy` con el perfil `fogcv` y los parámetros del ambiente) y `infra/destruir.ps1` / `.sh`
- [ ] `infra/README.md`: cómo desplegar, actualizar y destruir

**CI/CD**

- [ ] `.github/workflows/ci.yml`, en cada PR: `ruff check`, `pytest` y `cfn-lint infra/*.yaml`
  - Mientras no haya tests, `pytest` termina con código 5 ("no encontró tests"). Tratarlo como éxito: `pytest || [ $? -eq 5 ]`
  - Corregir en esta misma fase lo que `ruff` marque en el código existente
- [ ] El dueño del repo crea las variables de GitHub Actions (*Settings → Secrets and variables → Actions*): `AWS_ROLE_ARN`, con el ARN del rol de despliegue (sale del stack `fogcv-bootstrap`), y `CORREO_ALERTAS`
- [ ] `.github/workflows/deploy-dev.yml`, al fusionar en `develop`: asume el rol OIDC y despliega `fogcv-dev` con `infra/parametros/dev.json`

**Hecho cuando:**
- `infra/desplegar.ps1 dev` crea el stack desde cero sin errores;
- `infra/destruir.ps1 dev` lo borra completo;
- un PR de prueba tiene el CI en verde y, al fusionarse, despliega `dev` automáticamente.

**Notas de entrega:** _(completar al cerrar la fase)_

---

## Fase 2 — Recepción de eventos

**Objetivo:** que un evento enviado con la API key llegue a DynamoDB validado, y que dispare un correo si cumple una regla.

**Requisitos:** Fase 1.

Carpetas: `cloud_aws/procesar_eventos/`, `cloud_aws/reglas.json`, `infra/template.yaml`

**API** (en `infra/template.yaml`)

- [ ] REST API `fogcv-<env>-api`, con una etapa llamada `<env>`
- [ ] `POST /events` integrado directo con SQS: integración `AWS` con `Action=SendMessage` y un rol propio para API Gateway. Responde `202`
- [ ] Modelo JSON Schema del evento ([Anexo A](#anexo-a--contrato-de-la-api)) y validador de cuerpo: un evento inválido recibe `400` y no llega a la cola
- [ ] API key obligatoria. Dos keys en dos planes de uso, cada uno con su límite de peticiones y su cuota diaria:
  - `fog`: escritura y lectura
  - `lectura`: para la app y el panel
- [ ] En el plan de uso de `lectura`, límite 0 para `POST /events` y `POST /snapshots/url`. Verificar que responde `429`; si no funciona, anotarlo como riesgo aceptado
- [ ] Script `infra/obtener-api-key.ps1` / `.sh` que imprime una key para copiarla al `.env` (nunca al repo)

**Lambda `procesar_eventos`**

- [ ] Partir de `cloud_aws/lambda_function.py`. Su validación del `POST` y el manejo de `Decimal` pasan a `procesar_eventos`, y su `GET` sirve de base para `consultas` (Fase 3)
- [ ] Python 3.12, 128 MB, timeout 10 s, rol propio (solo puede escribir en las dos tablas y publicar en SNS), log group con 7 días de retención
- [ ] Mapeo SQS → Lambda: lotes de hasta 10 mensajes, `ReportBatchItemFailures` y concurrencia máxima 2
- [ ] Validar cada mensaje y devolver en `batchItemFailures` solo los que fallan
- [ ] Agregar `expires_at` (ahora + 30 días, en segundos epoch) y `dia`
- [ ] Un `node_heartbeat` actualiza la tabla de nodos y no se guarda como evento
- [ ] Reglas en `cloud_aws/reglas.json` (ej. `person` entre 22:00 y 06:00, hora de Perú). Si un evento cumple una regla: `alert` = `"1"`, `alert_rule` = nombre de la regla, y se publica en SNS
- [ ] Tests con `pytest` + `moto`, sin AWS real: evento guardado, TTL, regla que dispara, regla que no dispara, mensaje inválido y latido

**Hecho cuando:** con `curl` y la key `fog`:
- un evento válido recibe `202` y aparece en la tabla;
- sin key se recibe `403`;
- con JSON inválido se recibe `400`;
- un evento que cumple una regla manda el correo;
- la DLQ queda vacía.

**Notas de entrega:** _(completar al cerrar la fase)_

---

## Fase 3 — Consultas y fotos

**Objetivo:** que la app y el panel puedan leer eventos, nodos y fotos.

**Requisitos:** Fase 2.

Carpetas: `cloud_aws/consultas/`, `cloud_aws/snapshot_url/`, `infra/template.yaml`

- [ ] Lambda `consultas`, `GET /events` con los filtros del [Anexo A](#anexo-a--contrato-de-la-api):
  - elige el índice según el filtro;
  - sin filtros usa `dia-timestamp` (hoy y ayer);
  - **nunca hace `Scan`** sobre la tabla de eventos;
  - pagina con `next`.
- [ ] Parámetros inválidos responden `400`: `limit` no numérico o fuera de 1–100, fechas mal formadas
- [ ] Cada evento que tiene `s3_key` se devuelve con `foto_url`, una URL prefirmada GET de 5 minutos
- [ ] `GET /nodes`: lee la tabla de nodos (es pequeña, aquí sí se permite `Scan`) y marca `en_linea` si el último latido tiene menos de 90 s
- [ ] Lambda `snapshot_url`, `POST /snapshots/url`: devuelve `{url, s3_key}`, con una URL prefirmada PUT de 5 minutos y `s3_key` = `snapshots/<device_id>/<timestamp>.jpg`
- [ ] CORS en `GET /events` y `GET /nodes`: método `OPTIONS` sin API key, y cabeceras CORS también en las respuestas de error de API Gateway
- [ ] Rol propio con los permisos mínimos y log group de 7 días para cada Lambda
- [ ] Tests con `pytest` + `moto` para las dos funciones

**Hecho cuando:** con la key `lectura`:
- `GET /events?label=person` devuelve los eventos de la Fase 2, del más nuevo al más viejo;
- `limit=abc` recibe `400`;
- una foto subida con la URL de `snapshot_url` se ve en el navegador al abrir su `foto_url`.

**Notas de entrega:** _(completar al cerrar la fase)_

---

## Fase 4 — Nodo fog robusto

**Objetivo:** que el fog no se bloquee, no pierda eventos, mande solo cambios reales y hable con la nube nueva.

**Requisitos:** Fase 0 para el trabajo local; Fase 3 para probar contra AWS.

Carpeta: `fog_gateway/`

**Servidor y envío**

- [ ] Configuración solo desde `.env`, sin URLs por defecto en el código
- [ ] Declarar `/infer` como `def` (FastAPI lo corre en otro hilo): la inferencia deja de bloquear el servidor
- [ ] Cola persistente en SQLite (`cola.db`): `/infer` solo encola y responde. **Un único** proceso de fondo envía, con reintento y backoff exponencial. Si hubiera dos, se duplicarían y perderían eventos
- [ ] Una respuesta `400` manda el evento a la tabla `descartados`. Con `403` o `429` se pausa y se reintenta, porque son errores de configuración o de límite, no del evento
- [ ] Eventos con el formato del [Anexo A](#anexo-a--contrato-de-la-api): `fog_node_id`, `timestamp` en UTC con `Z`, `counts` en la raíz y header `x-api-key`
- [ ] Latido del nodo (`node_heartbeat`) cada 30 s, haya o no objetos, con sus métricas: FPS, eventos pendientes en la cola y latencia media

**Filtro**

- [ ] Un cambio cuenta solo si se mantiene **3 frames seguidos**, incluido el paso a escena vacía (o usar `model.track()`)
- [ ] Revisar `CONF_THRESHOLD` y `LOW_CONF_MAX` para que una escena quieta no mande un evento cada 4 s
- [ ] Flag `FORWARD_ALL=1` que envía un evento por cada frame (para el Experimento 1)

**Fotos, métricas y despliegue**

- [ ] Por cada evento: miniatura JPEG de 320 px como máximo, URL pedida a `/snapshots/url`, `PUT` a S3 y `s3_key` en el evento
- [ ] `/metrics` separa recibidos, enviados, fallidos, pendientes y descartados. Los fallidos ya no cuentan como invocaciones evitadas
- [ ] Anunciar el nodo por mDNS (`_fogcv._tcp`, con la librería `zeroconf`)
- [ ] Usar GPU (CUDA) si existe; si no, el modelo exportado a ONNX en CPU
- [ ] `Dockerfile` y `docker-compose.yml`; versiones fijas en `requirements.txt`
- [ ] Tests unitarios del filtro y de la cola, sin cámara ni AWS. `test_local.py` pasa a `tests/` y lee su configuración del `.env`

**Hecho cuando:**
- con internet cortado 60 s no se pierde ningún evento: todos llegan a DynamoDB al volver la conexión;
- una escena quieta no genera eventos aparte del latido;
- dos laptops con distinto `FOG_NODE_ID` aparecen en `GET /nodes`.

**Notas de entrega:** _(completar al cerrar la fase)_

---

## Fase 5 — Migración y baja del prototipo

**Objetivo:** que todo use la nube nueva y desaparezca la API abierta.

**Requisitos:** Fase 4 (el fog ya envía a la API nueva).

- [ ] Prueba de punta a punta celular → fog → API nueva → DynamoDB
- [ ] Confirmar que los eventos del prototipo ya están exportados (Fase 0)
- [ ] Borrar los recursos creados a mano:
  - la API `fog-serverless-api`
  - la Lambda `fog-events-handler`
  - el rol `fog-events-handler-role-*` y su política
  - la tabla `fog_detections`
  - el log group `/aws/lambda/fog-events-handler`
- [ ] Borrar `cloud_aws/lambda_function.py` y actualizar `cloud_aws/README.md`

**Hecho cuando:** la URL antigua ya no responde y no queda en la cuenta ningún recurso del prototipo.

**Notas de entrega:** _(completar al cerrar la fase)_

---

## Fase 6 — Línea base en la nube

**Objetivo:** tener detección en la nube para comparar "fog vs nube" con datos reales y para el modo sin fog de la app.

**Requisitos:** Fase 2. Se recomienda tener aprobado el aumento de cuota de Lambda.

Carpeta: `cloud_aws/inferir_nube/`

- [ ] `Dockerfile` con YOLOv8n en ONNX y `onnxruntime`. Devuelve lo mismo que el `/infer` del fog
- [ ] Script `infra/subir-imagen.ps1` / `.sh`: construye la imagen, la etiqueta con el commit actual (`git rev-parse --short HEAD`) y la sube al ECR del bootstrap
- [ ] En la plantilla, parámetro `EtiquetaInferirNube`, vacío por defecto. Si está vacío, la función no se crea (condición de CloudFormation), así `dev` se sigue desplegando aunque todavía no exista la imagen
- [ ] La función: imagen de contenedor, 2048 MB y timeout 30 s
- [ ] Orden al cambiar la imagen:
  1. correr `subir-imagen`;
  2. poner la etiqueta nueva en `infra/parametros/dev.json`;
  3. abrir el PR; al fusionarse, el despliegue automático usa esa etiqueta.
- [ ] Ruta `POST /infer` en la API: recibe el JPEG binario (`image/jpeg` registrado como tipo binario) y exige API key
- [ ] Opcional: guardar cada frame como evento, para que el costo de "solo nube" del Experimento 1 incluya también la escritura
- [ ] Medir y anotar el arranque en frío; el Experimento 2 lo reporta aparte

**Hecho cuando:** un `curl` con un JPEG a `POST /infer` devuelve las mismas clases que el fog para la misma imagen (por ejemplo, `bus.jpg`), y el tiempo de respuesta en caliente queda anotado.

**Notas de entrega:** _(completar al cerrar la fase)_

---

## Fase 7 — App Android

**Objetivo:** pasar de una demo de una pantalla a una app de cuatro pantallas.

**Requisitos:** Fases 3 y 4; el modo sin fog necesita la Fase 6.

Carpeta: `edge_android/`

**Base**

- [ ] Agregar el Gradle wrapper al repo, para compilar desde la terminal y en el CI
- [ ] Sacar del código la URL de la API y la key `lectura`: `local.properties` → `BuildConfig` (con `buildFeatures { buildConfig = true }`)
- [ ] Corregir:
  - `deviceId` configurable;
  - que el FPS del README coincida con el código;
  - leer la URL y actualizar las cajas solo en el hilo principal.
- [ ] Medir el tiempo de ida y vuelta celular → fog → celular y mostrarlo (lo usa el Experimento 2)

**Pantallas**

- [ ] Navegación inferior con 4 pantallas: Cámara, Historial, Alertas y Ajustes
- [ ] **Cámara:** lo actual + estado del nodo (conectado, latencia) + botón de captura manual
- [ ] **Historial:** `GET /events?device_id=` con la foto (`foto_url`) y filtros por fecha y clase
- [ ] **Alertas:** `GET /events?alert=1`, consultado cada pocos segundos mientras la app está abierta
- [ ] **Ajustes:** `device_id`, nodo fog, FPS y calidad JPEG, guardados con DataStore

**Conexión**

- [ ] Descubrir el nodo por mDNS (`NsdManager`); escribir la IP a mano solo si falla
- [ ] **Modo sin fog:** si el nodo no responde, avisar y enviar los frames a `POST /infer` de la nube (Fase 6)
- [ ] Probar en al menos 2 celulares distintos

**Hecho cuando:**
- la app encuentra sola la laptop;
- muestra el historial con fotos;
- al apagar el fog pasa a modo sin fog y sigue mostrando cajas.

**Notas de entrega:** _(completar al cerrar la fase)_

---

## Fase 8 — Panel web

**Objetivo:** mostrar el sistema funcionando a quien supervisa todos los nodos.

**Requisitos:** Fase 3. La vista Fog vs nube se completa con los resultados de la Fase 9.

Carpeta: `panel/`

- [ ] Sitio estático (HTML + JS) que lee la URL de la API y la key `lectura` de un `config.js`, generado al desplegar a partir de los `Outputs` del stack
- [ ] Vista **En vivo:** eventos con foto, filtros por cámara, nodo y clase, y actualización automática
- [ ] Vista **Nodos fog:** si está en línea, último latido, FPS, eventos pendientes en la cola y latencia (sale de `GET /nodes`)
- [ ] Vista **Alertas:** reglas de `reglas.json` y alertas recientes
- [ ] Vista **Fog vs nube:** gráficas hechas a partir de los CSV de `experiments/resultados/`
- [ ] Publicación al bucket `panel` (`aws s3 sync`) incluida en `infra/desplegar`

**Hecho cuando:** el panel publicado en S3 muestra eventos reales de `dev` con su foto y el estado de las laptops conectadas.

**Notas de entrega:** _(completar al cerrar la fase)_

---

## Fase 9 — Experimentos

**Objetivo:** medir lo que el proyecto afirma, de forma reproducible.

**Requisitos:** Fases 4, 6 y 8.

Carpeta: `experiments/`

**Preparación**

- [ ] Grabar 3 videos: escena quieta, persona que entra y sale, varias personas. Anotar a mano los cambios reales de cada uno: es la verdad de referencia
- [ ] `experiments/correr.py`: manda un video al fog o a la nube como si fuera la cámara, con FPS y número de flujos configurables, y guarda un CSV

**Experimentos**

- [ ] **Exp. 1 — Fog vs nube:** se comparan tres modos:
  - el filtro del fog;
  - reenviar todo (`FORWARD_ALL`);
  - solo nube (Fase 6).

  Se mide: invocaciones, bytes subidos y costo estimado por hora.
- [ ] **Exp. 2 — Latencia:** edge → fog → respuesta frente a edge → nube → respuesta. Se mide la media y el p95; los arranques en frío se reportan aparte
- [ ] **Exp. 3 — Calidad del filtro:** eventos por minuto y cambios reales perdidos, comparados con el prototipo (un evento cada ~4,2 s)
- [ ] **Exp. 4 — Corte de red de 60 s:** eventos encolados, eventos perdidos (meta: 0) y tiempo hasta resincronizar
- [ ] **Exp. 5a — Carga sobre el fog:** 1, 2 y 4 flujos a la vez; se mide los FPS atendidos y la latencia
- [ ] **Exp. 5b — Ráfaga hacia la nube:** varios nodos simulados; en CloudWatch se mide la profundidad de la cola SQS, las Lambdas rechazadas y la DLQ
- [ ] Resultados en `experiments/resultados/*.csv`, con sus gráficas (también en la vista Fog vs nube del panel)

**Hecho cuando:** hay CSV y gráficas de los 5 experimentos, y cada uno se repite con un comando documentado en `experiments/README.md`.

**Notas de entrega:** _(completar al cerrar la fase)_

---

## Fase 10 — Cierre y demo

**Objetivo:** entregar el proyecto funcionando, documentado y presentado.

**Requisitos:** todas las fases anteriores.

**Prueba de punta a punta en `dev`**

- [ ] Celular → fog → SQS → DynamoDB: el evento aparece en el panel
- [ ] La foto del evento se ve en el panel y en la app
- [ ] Una regla de alerta manda el correo
- [ ] Con internet cortado, el fog encola y luego resincroniza sin pérdidas
- [ ] Dos nodos fog distintos aparecen en la vista de nodos
- [ ] La app pasa a modo sin fog al apagar la laptop

**Entrega**

- [ ] PR `develop → main` aprobado, etiqueta `v1.0` y stack `fogcv-prod` desplegado con el panel accesible
- [ ] README principal: arquitectura, cómo correr cada parte y resultados
- [ ] Nota de licencia en el README: Ultralytics usa AGPL-3.0 y el repo declara MIT
- [ ] Informe en LaTeX (`docs/informe/`): arquitectura, decisiones, experimentos y conclusiones
- [ ] Diapositivas y ensayo de la demo **con el hotspot de un celular**, porque la red de la universidad puede bloquear la conexión celular ↔ laptop
- [ ] Después de la presentación:
  - destruir `fogcv-dev` y `fogcv-prod`;
  - vaciar ECR y los buckets;
  - desactivar las access keys que ya no se usen.

**Notas de entrega:** _(completar al cerrar la fase)_

---

## Riesgos

| Riesgo | Efecto | Mitigación |
|---|---|---|
| Límite de 10 ejecuciones simultáneas de Lambda | Llamadas rechazadas en las ráfagas y eventos que caen a la DLQ | Pedir el aumento (Fase 0), concurrencia máxima 2 en la cola y 5 intentos |
| La laptop no tiene GPU | Menos FPS de los esperados | Modelo en ONNX y bajar la entrada a 320×320 |
| La red de la universidad bloquea celular ↔ laptop o el mDNS | La app no llega al fog | Hotspot del celular o router propio; IP a mano en Ajustes |
| Alguien cambia algo en la consola | GitHub y AWS dejan de coincidir | Todo por CloudFormation; detectar diferencias con `aws cloudformation detect-stack-drift` |
| Varias personas despliegan a la vez | Cambios que se pisan | `dev` solo se despliega desde GitHub Actions |
| Gasto inesperado | Cargo a la tarjeta del dueño de la cuenta | Presupuesto con alertas (Fase 1); destruir todo al terminar |
| La key `lectura` queda visible en el panel y en el APK | Alguien la usa | Plan de uso con límites bajos y sin escritura (Fase 2) |

---

## Anexo A — Contrato de la API

> Versión 1. Al terminar la Fase 0, la fuente oficial pasa a ser `docs/api.md`.

Todas las rutas requieren el header `x-api-key`, salvo los `OPTIONS` de CORS.

| Método y ruta | Quién la usa | Key | Destino | Respuestas |
|---|---|---|---|---|
| `POST /events` | Nodo fog | `fog` | SQS | `202` encolado · `400` inválido · `403` sin key · `429` límite |
| `POST /snapshots/url` | Nodo fog | `fog` | Lambda `snapshot_url` | `200` `{url, s3_key}` |
| `GET /events` | App, panel | `lectura` | Lambda `consultas` | `200` lista · `400` parámetros inválidos |
| `GET /nodes` | Panel | `lectura` | Lambda `consultas` | `200` lista |
| `POST /infer` | App en modo sin fog, experimentos | `fog` o `lectura` | Lambda `inferir_nube` | `200` detecciones |

### Evento (`POST /events`)

```json
{
  "device_id": "cam-aqp-01",
  "fog_node_id": "fog-01",
  "timestamp": "2026-12-02T21:15:03.120Z",
  "event_type": "new_detection",
  "label": "person",
  "confidence": 0.91,
  "count": 1,
  "bbox": [112.0, 40.5, 388.2, 470.0],
  "counts": {"person": 1},
  "fog_latency_ms": 38.4,
  "edge_latency_ms": 12.1,
  "s3_key": "snapshots/cam-aqp-01/2026-12-02T21-15-03-120Z.jpg"
}
```

- **Campos obligatorios:** `device_id`, `fog_node_id`, `timestamp`, `event_type` y `label`. Los demás son opcionales.
- **`timestamp`:**
  - lo pone el fog, en UTC, con formato `YYYY-MM-DDTHH:MM:SS.sssZ`;
  - si el fog reintenta un envío, el mismo `timestamp` sobrescribe el mismo registro en vez de duplicarlo.
- **`event_type`:**
  - `new_detection`;
  - `state_change`;
  - `scene_cleared`: la escena quedó vacía, con `label` = `"none"`;
  - `low_confidence`;
  - `heartbeat`: la escena sigue con objetos y sin cambios;
  - `node_heartbeat`: latido del nodo, ver abajo.
- **La nube agrega:**
  - `expires_at`: número, en segundos epoch, a 30 días;
  - `dia`: `YYYY-MM-DD`;
  - si el evento cumple una regla, `alert` = `"1"` y `alert_rule` = nombre de la regla.

### Latido del nodo

Va por la misma ruta `POST /events`. La nube lo guarda en la tabla de nodos, no en la de eventos.

```json
{
  "device_id": "fog-01",
  "fog_node_id": "fog-01",
  "timestamp": "2026-12-02T21:15:30.000Z",
  "event_type": "node_heartbeat",
  "label": "none",
  "metrics": {"fps": 3.1, "pendientes": 0, "latencia_media_ms": 34.2}
}
```

### Consulta de eventos (`GET /events`)

Parámetros opcionales:
- `device_id`, `fog_node_id`, `label`;
- `alert=1`;
- `desde` y `hasta`, en ISO-8601 UTC;
- `limit`: de 1 a 100, por defecto 20;
- `next`: el token de paginación de la respuesta anterior.

Índice que se usa según el filtro: `device_id` → la tabla; `fog_node_id`, `label` o `alert` → su GSI; sin filtro → `dia-timestamp` (hoy y ayer). Si llegan varios filtros, se consulta por el primero de esa lista y los demás se aplican como filtro.

```json
{ "count": 1, "items": [ { "device_id": "cam-aqp-01", "label": "person", "foto_url": "https://...", "...": "..." } ], "next": null }
```

### Nodos (`GET /nodes`)

```json
{ "items": [ { "fog_node_id": "fog-01", "en_linea": true, "ultimo_latido": "2026-12-02T21:15:30.000Z", "metrics": { "fps": 3.1, "pendientes": 0, "latencia_media_ms": 34.2 } } ] }
```

### Inferencia en la nube (`POST /infer`)

Cuerpo: JPEG binario con `Content-Type: image/jpeg`. Parámetro: `device_id`. Responde lo mismo que el `/infer` del fog:

```json
{ "detections": [ { "label": "person", "confidence": 0.91, "bbox": [112.0, 40.5, 388.2, 470.0] } ], "counts": { "person": 1 }, "frame_width": 640, "frame_height": 480, "latency_ms": 180.5 }
```
