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
| **Fase en curso** | Ninguna. Sigue la Fase 10 — Cierre y demo: sus requisitos (todas las fases anteriores) ya están ✅ |
| **Responsable** | _(por asignar)_ |
| **Última actualización** | 2026-12-06 |
| **Bloqueos** | Ninguno |
| **Fecha de entrega** | _(por definir; cuando se sepa, repartir las fechas objetivo de la tabla de abajo)_ |

| Fase | Estado | Responsable | Fecha objetivo | PR |
|---|---|---|---|----|
| 0 — Preparación de la cuenta y el repo | ✅ | Yamil | |    |
| 1 — Cimientos en AWS y CI/CD | ✅ | Yamil | | #3 |
| 2 — Recepción de eventos | ✅ | Diego | | #6 |
| 3 — Consultas y fotos | ✅ | Jhonatan | | #8 |
| 4 — Nodo fog robusto | ✅ | Antony | | #10, #12 |
| 5 — Migración y baja del prototipo | ✅ | Sergio | | #14, #15 |
| 6 — Línea base en la nube | ✅ | Jhonatan | | #17 |
| 7 — App Android | ✅ | Antony | | #21, #22 |
| 8 — Panel web | ✅ | Yamil | | #24 |
| 9 — Experimentos | ✅ | Sergio | | _(PR)_ |
| 10 — Cierre y demo | ⬜ | | |    |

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
8. Abre un pull request hacia `develop`. Otro integrante lo revisa, se fusiona y la fase pasa a ✅.
9. Abre un pull request `develop` → `main` y fusiónalo, para que la fase terminada quede en `main`.

**Antes de tu primera fase (incorporación).** Una sola vez por integrante:

1. Pedir al dueño del repo que te agregue como colaborador en GitHub, con permiso de escritura.
2. Crear tu access key: consola de AWS → tu usuario (arriba a la derecha) → *Security credentials* → *Create access key* → *Command Line Interface (CLI)*.
3. Configurar el perfil con `aws configure --profile fogcv` (región `us-east-1`, formato `json`) y verificarlo con `aws sts get-caller-identity --profile fogcv`.
   - Si en Windows `aws` abre una ventana para elegir un programa, tienes dos versiones instaladas. Usa la ruta completa de la versión 2: `& "C:\Program Files\Amazon\AWSCLIV2\aws.exe"`.
4. Copiar `.env.example` a `.env` y completarlo.

Ya incorporados: Yamil, Diego, Jhonatan.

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
| D3 | API Gateway de tipo **REST API**, no HTTP API | La REST API trae API keys, planes de uso con límites y validación del JSON. La HTTP API no tiene API keys y, con la integración directa a SQS, aceptaría cualquier cosa con `2xx` | Tomada (03/12/2026) |
| D4 | Un solo ambiente `dev` para trabajar. `prod` se crea con la misma plantilla solo para la demo final | Menos trabajo y menos consumo del límite de Lambda | Tomada (03/12/2026) |
| D5 | Inferencia en la nube **solo como línea base** (Fase 6): para los experimentos y el modo sin fog | Sin ella no hay comparación "fog vs nube" real. En operación normal el video no sale de la red local | Tomada (03/12/2026) |
| D6 | Las API keys viven en API Gateway y se obtienen con un script. No se usa SSM | CloudFormation no puede crear parámetros SSM cifrados | Tomada (03/12/2026) |
| D7 | Fechas en UTC con formato `YYYY-MM-DDTHH:MM:SS.sssZ`. Las reglas de alerta usan la hora de Perú (UTC−5 fijo) | `timestamp` es la clave de orden en DynamoDB: si se mezclan formatos se rompen el orden y los rangos | Tomada (03/12/2026) |
| D8 | El Experimento 5 tiene dos partes: carga sobre el fog (5a) y ráfaga hacia la nube (5b) | La propuesta medía el fog y el plan anterior medía la nube. Las dos mediciones sirven | Tomada (03/12/2026) |
| D9 | **No se usa MFA** en los usuarios IAM | El grupo prefiere no complicar el acceso. Es un riesgo aceptado: los 5 son administradores y una contraseña filtrada da control total de la cuenta. Se compensa con la política de contraseñas (Fase 0) y la alerta de presupuesto (Fase 1) | Tomada (03/12/2026) |
| D10 | Los 5 usuarios **siguen siendo administradores** | CloudFormation crea roles de IAM: con permisos más finos, quien despliega se topa con errores de permisos | Tomada (03/12/2026) |
| D11 | Las ramas **no se protegen** en GitHub. El flujo de [Reglas](#5-reglas-del-equipo) es un acuerdo del grupo, que GitHub no hace cumplir | El grupo prefiere no complicarse, y se trabaja una fase a la vez | Tomada (03/12/2026) |
| D12 | El panel muestra **el sistema trabajando**, no solo datos: portada con la arquitectura en vivo, **ahorro del fog en vivo** (el nodo lo manda en su latido) y un **dashboard de CloudWatch** definido en la plantilla | En la demo tiene que verse lo que el proyecto afirma: que el fog ahorra invocaciones y ancho de banda, y que la parte serverless funciona. El fog ya calculaba esas cifras y la API ya las acepta, así que el costo es bajo | Tomada (05/12/2026) |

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

1. Una rama por fase. PR **siempre hacia `develop`**, nunca directo a `main` (salvo `hotfix/`).
2. Desde la Fase 1, no se fusiona un PR que tenga el CI en rojo.
3. Otro integrante revisa el PR antes de fusionarlo.
4. Se fusiona con **squash** y se borra la rama.
5. En el mismo PR se marcan las casillas y se actualiza el [Estado actual](#0-estado-actual).
6. Al cerrar una fase: PR `develop` → `main`, fusionado con **"Create a merge commit"**, nunca con squash. Si se aplasta, `main` y `develop` divergen y los siguientes PR traen conflictos. Así `main` tiene siempre las fases terminadas.

Las ramas no están protegidas en GitHub (D11): estas reglas son un acuerdo del grupo.

### Commits

Formato `tipo(capa): descripción en minúsculas`, como ya usa el repo: `feat(cloud): lambda consultas`, `fix(fog): no bloquear /infer`, `docs(exp): resultados experimento 2`.

### Nombres en AWS

- Stacks: `fogcv-bootstrap` (una sola vez), `fogcv-dev` y `fogcv-prod`.
- Recursos: prefijo `fogcv-<env>-`, con las etiquetas `proyecto=fogcv` y `env=<env>`.
- Perfil local de la CLI: `fogcv`.

### Prohibido

- Subir al repo credenciales, URLs de la API, API keys o el número de cuenta. Van en `.env`, que está en `.gitignore`.
- Push directo a `main` o `develop`: todo entra por PR.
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

- [x] Decidir si se usa MFA en los usuarios IAM: no se usa (D9)
- [x] Política de contraseñas de la cuenta: mínimo 12 caracteres (`aws iam update-account-password-policy`)
- [x] Revisar si los 5 usuarios necesitan ser administradores: siguen siéndolo (D10)
- [x] Pedir el aumento de ejecuciones simultáneas de Lambda a 1000 y anotar el número de caso en las Notas de entrega (puede tardar días):
  `aws service-quotas request-service-quota-increase --service-code lambda --quota-code L-B99A9384 --desired-value 1000 --profile fogcv`
- [x] Configurar el perfil `fogcv` (Yamil). Los demás lo hacen al incorporarse (ver [Cómo usar este plan](#1-cómo-usar-este-plan))
- [x] Limitar las peticiones de la API del prototipo mientras siga viva, porque es pública y no tiene autenticación. Su id se obtiene con `aws apigatewayv2 get-apis --profile fogcv`:
  `aws apigatewayv2 update-stage --api-id <id> --stage-name '$default' --default-route-settings DetailedMetricsEnabled=true,ThrottlingBurstLimit=10,ThrottlingRateLimit=5 --profile fogcv`
- [x] Exportar los eventos del prototipo para usarlos como "antes" en el Experimento 3:
  `mkdir -p experiments/linea_base && aws dynamodb scan --table-name fog_detections --profile fogcv --output json > experiments/linea_base/eventos_prototipo.json`
  Correrlo en Git Bash, Linux o macOS: en la PowerShell de Windows, `>` guarda el archivo en UTF-16

**Repo**

- [x] Agregar colaboradores en GitHub: pasa a la incorporación de cada integrante (ver [Cómo usar este plan](#1-cómo-usar-este-plan))
- [x] Crear `develop` desde `main`
- [x] Decidir si se protegen `main` y `develop` en GitHub: no se protegen (D11)
- [x] Quitar la URL de la API, el número de cuenta y las rutas `/home/antony/...` de los README, de `fog_gateway/config.py` y de `fog_gateway/test_local.py`
- [x] Crear `.env.example`, sin valores reales, con las variables que el código lee hoy (`AWS_EVENTS_URL`, `MODEL_PATH`, `CONF_THRESHOLD`, `LOW_CONF_MAX`, `DEBOUNCE_SECONDS`, `HEARTBEAT_SECONDS`, `FOG_HOST`, `FOG_PORT`) y, comentadas, las que agrega la Fase 4 (`AWS_API_KEY`, `FOG_NODE_ID`, `FORWARD_ALL`)
- [x] Crear `docs/api.md` a partir del Anexo A, junto con `docs/ejemplos/evento.json` y `docs/ejemplos/latido_nodo.json`. Desde ahí, `docs/api.md` es la fuente oficial y el Anexo A se reemplaza por un enlace
- [x] Confirmar o cambiar las decisiones D3–D8: confirmadas el 03/12/2026

**Hecho cuando:**
- la solicitud de cuota está enviada;
- `develop` existe y está subida a GitHub;
- `git grep -nE "execute-api|/home/antony" -- ":!PLAN_DE_TRABAJO.md"` no devuelve nada;
- D3–D8 están confirmadas y `docs/api.md` está acordado.

**Notas de entrega:**

*Hecho el 03/12/2026 (Yamil):*

- **Límite a la API del prototipo** (`fog-serverless-api`, etapa `$default`): 5 peticiones/s con picos de 10. Se comprobó que sigue respondiendo `200`.
- **Política de contraseñas:**
  - mínimo 12 caracteres, con mayúsculas, minúsculas, números y símbolos;
  - no se pueden repetir las últimas 3;
  - cada usuario puede cambiar la suya;
  - no expiran.

  Aplica a cada usuario la próxima vez que cree o cambie su contraseña.
- **Cuota de Lambda:** solicitud de 10 → 1000 ejecuciones simultáneas enviada (id de la solicitud `01b6126d78ed47a18e2e8e41c2a068c1yigXokp2`, estado `PENDING`). AWS asigna el número de caso después. Para ver el estado:
  `aws service-quotas list-requested-service-quota-change-history --service-code lambda --profile fogcv`
- **Eventos del prototipo exportados** en `experiments/linea_base/eventos_prototipo.json`: los 68 eventos, sin paginación pendiente. Qué contienen y cómo leerlos está en `experiments/linea_base/README.md`.
- **Repo sin la URL, el número de cuenta ni las rutas personales:**
  - `fog_gateway/config.py` ya no tiene una URL por defecto. Si falta `AWS_EVENTS_URL`, el fog avisa al arrancar y no envía eventos.
  - `test_local.py` se salta la verificación en AWS si falta esa variable.
  - El historial de git todavía tiene la URL. Por eso la API se da de baja en la Fase 5.
- **`.env.example`:** se usó `AWS_EVENTS_URL`, que es el nombre que ya lee el código, en vez del `AWS_API_URL` que decía el plan. La Fase 4 decide si se renombra. Se agregó `!.env.example` al `.gitignore`, porque `.env.*` lo estaba ignorando.
- **`docs/api.md`:** quedó como propuesta. Pasa a "acordado" cuando el grupo confirme D3–D8.

*Cierre (03/12/2026):*

- El grupo confirmó D3–D8, así que `docs/api.md` pasa a "acordado".
- Decisiones nuevas: sin MFA (D9), los 5 siguen como administradores (D10) y las ramas no se protegen en GitHub (D11).
- Los perfiles `fogcv` y los colaboradores de GitHub no bloquean: pasan a la incorporación de cada integrante (ver [Cómo usar este plan](#1-cómo-usar-este-plan)).
- La cuota de Lambda seguía en `PENDING` al cerrar. Quien tome la Fase 1 revisa su estado con el comando de arriba.

---

## Fase 1 — Cimientos en AWS y CI/CD

**Objetivo:** que la base de la nube se cree y se destruya con un comando, y que GitHub despliegue `dev` solo.

**Requisitos:** Fase 0.

Carpetas: `infra/`, `.github/workflows/`

**Stack `fogcv-bootstrap`** (`infra/bootstrap.yaml`, se despliega una sola vez desde la CLI)

- [x] Bucket de artefactos para `aws cloudformation package`
- [x] Repositorio ECR `fogcv-inferir-nube` (lo usa la Fase 6)
- [x] Presupuesto mensual con alerta por correo al 50 % y al 80 % (`AWS::Budgets::Budget`)
- [x] Proveedor OIDC de GitHub y un rol de despliegue que solo este repo puede asumir, desde `develop` y `main`

**Stack de la aplicación** (`infra/template.yaml`, parámetro `Env` = `dev` | `prod`)

- [x] Tabla de eventos `fogcv-<env>-eventos`: PK `device_id` (S), SK `timestamp` (S), modo bajo demanda, TTL en `expires_at`
- [x] Índices secundarios (GSI):
  - `label-timestamp`
  - `fog_node_id-timestamp`
  - `alert-timestamp`: `alert` es texto y solo existe cuando hubo una alerta
  - `dia-timestamp`: `dia` = `YYYY-MM-DD`, para pedir "los últimos eventos" sin filtro
- [x] Tabla de nodos `fogcv-<env>-nodos`: PK `fog_node_id`, guarda el último latido y las métricas de cada laptop
- [x] Cola SQS `eventos` (visibilidad 60 s) + `eventos-dlq` con `maxReceiveCount` = 5. Con solo 10 ejecuciones simultáneas, 3 intentos mandarían a la DLQ eventos que Lambda rechazó por falta de capacidad
- [x] SNS `alertas` con suscripción por correo (parámetro `CorreoAlertas`)
- [x] Alarma de CloudWatch: si la DLQ tiene mensajes, avisa por SNS `alertas`
- [x] Bucket S3 `snapshots` (privado, borra los objetos a los 30 días) y bucket S3 `panel` (web estática, con lectura pública solo en ese bucket)
- [x] `Outputs` con los nombres y ARN que usarán las fases siguientes
- [x] Parámetros que no son secretos en `infra/parametros/dev.json` y `prod.json`, dentro del repo. Los correos (alertas y presupuesto) no van al repo, porque es público: van en el `.env` de cada uno y en un secret de GitHub Actions
- [x] Scripts `infra/desplegar.ps1` y `infra/desplegar.sh` (`package` + `deploy` con el perfil `fogcv` y los parámetros del ambiente) y `infra/destruir.ps1` / `.sh`
- [x] `infra/README.md`: cómo desplegar, actualizar y destruir

**CI/CD**

- [x] `.github/workflows/ci.yml`, en cada PR: `ruff check`, `pytest` y `cfn-lint infra/*.yaml`
  - Mientras no haya tests, `pytest` termina con código 5 ("no encontró tests"). Tratarlo como éxito: `pytest || [ $? -eq 5 ]`
  - Corregir en esta misma fase lo que `ruff` marque en el código existente
- [x] Un administrador del repo crea los **secrets** de GitHub Actions (*Settings → Secrets and variables → Actions*): `AWS_ROLE_ARN`, con el ARN del rol de despliegue (salida `RolDespliegueArn` del stack `fogcv-bootstrap`), y `CORREO_ALERTAS`. Secrets y no variables: los logs de un repo público son públicos y GitHub solo oculta los secrets
- [x] `.github/workflows/deploy-dev.yml`, al fusionar en `develop`: asume el rol OIDC y despliega `fogcv-dev` con `infra/parametros/dev.json`

**Hecho cuando:**
- `infra/desplegar.ps1 dev` crea el stack desde cero sin errores;
- `infra/destruir.ps1 dev` lo borra completo;
- un PR de prueba tiene el CI en verde y, al fusionarse, despliega `dev` automáticamente.

**Notas de entrega:**

*Avance del 03/12/2026 (Yamil):*

- **Stacks desplegados:** `fogcv-bootstrap` y `fogcv-dev`. `dev` se creó con `desplegar.sh`, se borró con `destruir.ps1` sin dejar recursos y se volvió a crear con `desplegar.ps1` (unos 2 minutos cada paso). Volver a desplegar sin cambios no falla.
- **Comprobado en AWS:**
  - la tabla de eventos tiene los 4 GSI y el TTL en `expires_at`;
  - la cola tiene `maxReceiveCount` = 5 y visibilidad de 60 s;
  - el bucket del panel responde `200` y el de fotos `403` sin URL firmada;
  - con un mensaje en la DLQ, la alarma pasó a `ALARM` en unos 150 s y publicó en SNS.
- **Presupuesto** `fogcv-mensual`: USD 10, sin descontar créditos (si no, el gasto se vería en 0 mientras queden créditos y las alertas no saltarían).
- **Rol de GitHub** `fogcv-github-despliegue`: solo puede crear recursos `fogcv-dev-*` y `fogcv-prod-*`. Se comprobó con el simulador de IAM que no puede modificarse a sí mismo ni tocar el bootstrap, el presupuesto o el prototipo. Por eso, desde la Fase 2, todo recurso nuevo debe llamarse `fogcv-${Env}-...` o quedar sin nombre (ver `infra/README.md`).
- **Parámetros:** los archivos de `infra/parametros/` son listas de `"Clave=Valor"`, que leen igual la CLI, PowerShell y Bash. `CORREO_ALERTAS` sale del `.env` o del secret de GitHub.
- **Ruff:** la configuración está en `pyproject.toml` y las versiones de las herramientas en `requirements-dev.txt`. Se corrigió lo que marcaba en `fog_gateway/` (orden de imports y `datetime.UTC`). `cloud_aws/lambda_function.py` queda fuera porque es el código del prototipo y se borra en la Fase 5.
- **Cuota de Lambda:** AWS abrió el caso `179632439100569`; el límite sigue en 10.
- **Primer despliegue desde GitHub (falló y se corrigió):** el rol esperaba el formato clásico del token de GitHub (`repo:AntonyAroni/fog-serverless-computer-vision:...`), pero este repo usa IDs inmutables (`repo:AntonyAroni@82418212/fog-serverless-computer-vision@1477328521:...`). Se vio en CloudTrail. El bootstrap ahora recibe ese prefijo en el parámetro `SujetoGitHub` (ver `infra/README.md`).

*Cierre (03/12/2026):*

- Los secrets `AWS_ROLE_ARN` y `CORREO_ALERTAS` están creados en el repo.
- El CI pasó en verde en el PR #3 (20 s).
- El PR #3 se fusionó por error en `main` en vez de `develop`. Se corrigió adelantando `develop` hasta `main`, sin commits nuevos. Al abrir un PR, revisar que la base sea `develop`.
- "Desplegar dev" falló al principio por el formato del token de GitHub (ver la nota anterior). Tras corregir el rol, salió en verde: entró a AWS con el rol, empaquetó y desplegó `dev`. No había cambios que aplicar, así que el rol creará recursos por primera vez en la Fase 2; sus permisos ya se comprobaron con el simulador de IAM.

---

## Fase 2 — Recepción de eventos

**Objetivo:** que un evento enviado con la API key llegue a DynamoDB validado, y que dispare un correo si cumple una regla.

**Requisitos:** Fase 1.

Carpetas: `cloud_aws/procesar_eventos/`, `cloud_aws/reglas.json`, `infra/template.yaml`

**API** (en `infra/template.yaml`)

- [x] REST API `fogcv-<env>-api`, con una etapa llamada `<env>`
- [x] `POST /events` integrado directo con SQS: integración `AWS` con `Action=SendMessage` y un rol propio para API Gateway. Responde `202`
- [x] Modelo JSON Schema del evento ([`docs/api.md`](docs/api.md)) y validador de cuerpo: un evento inválido recibe `400` y no llega a la cola
- [x] API key obligatoria. Dos keys en dos planes de uso, cada uno con su límite de peticiones y su cuota diaria:
  - `fog`: escritura y lectura
  - `lectura`: para la app y el panel
- [x] En el plan de uso de `lectura`, límite 0 para `POST /events` y `POST /snapshots/url`. Verificar que responde `429`; si no funciona, anotarlo como riesgo aceptado
- [x] Script `infra/obtener-api-key.ps1` / `.sh` que imprime una key para copiarla al `.env` (nunca al repo)

**Lambda `procesar_eventos`**

- [x] Partir de `cloud_aws/lambda_function.py`. Su validación del `POST` y el manejo de `Decimal` pasan a `procesar_eventos`, y su `GET` sirve de base para `consultas` (Fase 3)
- [x] Python 3.12, 128 MB, timeout 10 s, rol propio (solo puede escribir en las dos tablas y publicar en SNS), log group con 7 días de retención
- [x] Mapeo SQS → Lambda: lotes de hasta 10 mensajes, `ReportBatchItemFailures` y concurrencia máxima 2
- [x] Validar cada mensaje y devolver en `batchItemFailures` solo los que fallan
- [x] Agregar `expires_at` (ahora + 30 días, en segundos epoch) y `dia`
- [x] Un `node_heartbeat` actualiza la tabla de nodos y no se guarda como evento
- [x] Reglas en `cloud_aws/reglas.json` (ej. `person` entre 22:00 y 06:00, hora de Perú). Si un evento cumple una regla: `alert` = `"1"`, `alert_rule` = nombre de la regla, y se publica en SNS
- [x] Tests con `pytest` + `moto`, sin AWS real: evento guardado, TTL, regla que dispara, regla que no dispara, mensaje inválido y latido

**Hecho cuando:** con `curl` y la key `fog`:
- un evento válido recibe `202` y aparece en la tabla;
- sin key se recibe `403`;
- con JSON inválido se recibe `400`;
- un evento que cumple una regla manda el correo;
- la DLQ queda vacía.

**Notas de entrega:**

*Hecho el 03/12/2026 (Diego):*

- **Despliegue:** `fogcv-dev` actualizado con `infra/desplegar.ps1 dev` desde la rama `feature/cloud-recepcion-eventos`, avisando al grupo. La URL de `POST /events` es la salida `ApiEventosUrl` del stack, y las keys se obtienen con `infra/obtener-api-key.ps1 dev fog|lectura`.
- **Verificación** con `infra/probar-fase2.ps1 dev`, 8 de 8 en verde:
  - `202` con la key `fog`, `403` sin key, `400` con JSON inválido y `429` al escribir con la key `lectura` (el límite 0 del plan de uso funciona);
  - el evento llegó a la tabla, el de las 23:00 de Perú quedó con `alert` = `"1"` y la DLQ quedó vacía;
  - llegó el correo "fogcv alerta: persona-de-noche".
- **Tests:** 31, con `pytest` + `moto`, sin AWS real. `test_procesar_eventos.py` cubre la Lambda; `test_contrato.py` comprueba que el modelo JSON Schema de la plantilla y los ejemplos de `docs/ejemplos/` coinciden.
- **Para las fases siguientes:**
  - El modelo de `POST /events` tiene `additionalProperties: false`: el fog (Fase 4) debe mandar exactamente los campos de `docs/api.md`, o recibe `400`.
  - `POST /events` responde `{"estado": "encolado"}`, sin el id del mensaje.
  - CloudFormation no vuelve a desplegar la API cuando cambian sus métodos: al agregar rutas, subir `ApiDespliegueV1` → `V2` (ver `infra/README.md`).
  - Cada ruta de escritura nueva (Fase 3: `POST /snapshots/url`) se agrega al `Throttle` del plan `lectura` con límite 0.
  - `procesar_eventos` empaqueta toda la carpeta `cloud_aws/` porque lee `cloud_aws/reglas.json`. El handler es `procesar_eventos.app.handler`.
  - `metrics` es palabra reservada de DynamoDB: se usa con alias en las expresiones.

- **Datos de prueba:** quedan en la tabla dos eventos con `device_id` = `prueba-fase2` (se borran solos a los 30 días).

---
## Fase 3 — Consultas y fotos

**Objetivo:** que la app y el panel puedan leer eventos, nodos y fotos.

**Requisitos:** Fase 2.

Carpetas: `cloud_aws/consultas/`, `cloud_aws/snapshot_url/`, `infra/template.yaml`

- [x] Lambda `consultas`, `GET /events` con los filtros de [`docs/api.md`](docs/api.md):
  - elige el índice según el filtro;
  - sin filtros usa `dia-timestamp` (hoy y ayer);
  - **nunca hace `Scan`** sobre la tabla de eventos;
  - pagina con `next`.
- [x] Parámetros inválidos responden `400`: `limit` no numérico o fuera de 1–100, fechas mal formadas
- [x] Cada evento que tiene `s3_key` se devuelve con `foto_url`, una URL prefirmada GET de 5 minutos
- [x] `GET /nodes`: lee la tabla de nodos (es pequeña, aquí sí se permite `Scan`) y marca `en_linea` si el último latido tiene menos de 90 s
- [x] Lambda `snapshot_url`, `POST /snapshots/url`: devuelve `{url, s3_key}`, con una URL prefirmada PUT de 5 minutos y `s3_key` = `snapshots/<device_id>/<timestamp>.jpg`
- [x] CORS en `GET /events` y `GET /nodes`: método `OPTIONS` sin API key, y cabeceras CORS también en las respuestas de error de API Gateway
- [x] Rol propio con los permisos mínimos y log group de 7 días para cada Lambda
- [x] Tests con `pytest` + `moto` para las dos funciones

**Hecho cuando:** con la key `lectura`:
- `GET /events?label=person` devuelve los eventos de la Fase 2, del más nuevo al más viejo;
- `limit=abc` recibe `400`;
- una foto subida con la URL de `snapshot_url` se ve en el navegador al abrir su `foto_url`.

**Notas de entrega:**

*Avance del 03/12/2026 (Jhonatan), rama `feature/cloud-consultas-fotos`:*

- **Código:**
  - `cloud_aws/consultas/app.py`: `GET /events` y `GET /nodes`, integración proxy. Se empaqueta solo su carpeta; el handler es `app.handler`.
  - `cloud_aws/snapshot_url/app.py`: `POST /snapshots/url`. Igual: solo su carpeta y `app.handler`.
  - En `infra/template.yaml`: las rutas `GET /events`, `GET /nodes`, `POST /snapshots/url` y los `OPTIONS` de CORS (integración `MOCK`, sin key); las respuestas `DEFAULT_4XX` y `DEFAULT_5XX` con cabeceras CORS; el modelo `SnapshotUrlV1`; las dos Lambdas con su rol y log group de 7 días. `ApiDespliegueV1` pasó a `ApiDespliegueV2`, y `/snapshots/url/POST` quedó con límite 0 en el plan `lectura`.
- **Permisos:**
  - `consultas` solo puede hacer `Query` en la tabla de eventos y sus índices (nunca `Scan`), `Scan` en la tabla de nodos y `GetObject` en `snapshots/*`.
  - `snapshot_url` solo puede hacer `PutObject` en `snapshots/*`.
  - Cada Lambda solo la puede invocar esta API, y solo con su método.
- **Decisiones sobre el contrato** (ya están en [`docs/api.md`](docs/api.md)):
  - El cuerpo de `POST /snapshots/url` es `{device_id, timestamp}`; `s3_key` cambia los `:` y el `.` del `timestamp` por `-`, como en el ejemplo de `docs/api.md`.
  - **El `PUT` a S3 debe llevar `Content-Type: image/jpeg`**, porque va en la firma. Lo necesita el fog en la Fase 4.
  - `desde` y `hasta` aceptan `YYYY-MM-DD` (día completo), `...THH:MM:SSZ` y `...THH:MM:SS.sssZ`.
  - Sin filtros se consultan los días de `desde` a `hasta` (máximo 31); sin `desde`, hoy y ayer.
  - Con filtros secundarios, una página puede traer menos de `limit` eventos y aun así tener `next`. Cada petición hace como máximo 10 consultas a DynamoDB.
- **Tests:** 86 en total (55 nuevos), con `pytest` + `moto`, sin AWS real. `test_consultas.py`, `test_snapshot_url.py` y dos casos nuevos en `test_contrato.py` (el modelo de `POST /snapshots/url`). Incluyen una prueba que falla si `consultas` hace `Scan` sobre la tabla de eventos, y suben y descargan una foto de verdad con las URLs prefirmadas. `requirements-dev.txt` agrega `s3` a `moto`.
- **Verificación:** `infra/probar-fase3.sh dev` revisa todo el "Hecho cuando" (21 pruebas). Antes de desplegar pasó 21 de 21 contra una API simulada con moto.
- **Límite conocido:** una URL prefirmada `PUT` no puede limitar el tamaño del archivo. Si hiciera falta, se cambia a un `POST` prefirmado con política.

*Cierre (03/12/2026):*

- **Despliegue:** `fogcv-dev` actualizado con `bash infra/desplegar.sh dev` desde la rama `feature/cloud-consultas-fotos` (commit `0df4410`), con el usuario IAM `Jonathan` desde AWS CloudShell. Terminó sin errores y conservó la suscripción de correo a las alertas.
- **Verificación** con `bash infra/probar-fase3.sh dev`, **21 de 21 en verde** contra AWS:
  - `GET /events?label=person` con la key `lectura` devuelve los eventos de la Fase 2 (`prueba-fase2`), del más nuevo al más viejo y solo con `label` = `person`;
  - `400` con `limit=abc` y con una fecha mal escrita; `403` sin key; `200` sin filtros, con `alert=1` y en `GET /nodes`;
  - CORS: los `OPTIONS` de `/events` y `/nodes` responden `200` sin key, y el `403` trae `Access-Control-Allow-Origin: *`;
  - `POST /snapshots/url`: `429` con la key `lectura`, `400` con un cuerpo inválido y `200` con la key `fog`, con el `s3_key` esperado;
  - la foto subida con la URL de `snapshot_url` (`PUT` `200`) vuelve en `foto_url` del evento; el `GET` de esa URL da `200` y descarga exactamente la misma foto.
- **Datos de prueba:** quedan en la tabla un evento con `device_id` = `prueba-fase3` y su foto en `snapshots/prueba-fase3/` (se borran solos a los 30 días).
- **Para CloudShell:** los scripts usan el perfil `fogcv`. En CloudShell se crea con `printf '[profile fogcv]\ncredential_source = EcsContainer\nregion = us-east-1\n' >> ~/.aws/config`.

---

## Fase 4 — Nodo fog robusto

**Objetivo:** que el fog no se bloquee, no pierda eventos, mande solo cambios reales y hable con la nube nueva.

**Requisitos:** Fase 0 para el trabajo local; Fase 3 para probar contra AWS.

Carpeta: `fog_gateway/`

**Servidor y envío**

- [x] Configuración solo desde `.env`, sin URLs por defecto en el código
- [x] Declarar `/infer` como `def` (FastAPI lo corre en otro hilo): la inferencia deja de bloquear el servidor
- [x] Cola persistente en SQLite (`cola.db`): `/infer` solo encola y responde. **Un único** proceso de fondo envía, con reintento y backoff exponencial. Si hubiera dos, se duplicarían y perderían eventos
- [x] Una respuesta `400` manda el evento a la tabla `descartados`. Con `403` o `429` se pausa y se reintenta, porque son errores de configuración o de límite, no del evento
- [x] Eventos con el formato de [`docs/api.md`](docs/api.md): `fog_node_id`, `timestamp` en UTC con `Z`, `counts` en la raíz y header `x-api-key`
- [x] Latido del nodo (`node_heartbeat`) cada 30 s, haya o no objetos, con sus métricas: FPS, eventos pendientes en la cola y latencia media

**Filtro**

- [x] Un cambio cuenta solo si se mantiene **3 frames seguidos**, incluido el paso a escena vacía (o usar `model.track()`)
- [x] Revisar `CONF_THRESHOLD` y `LOW_CONF_MAX` para que una escena quieta no mande un evento cada 4 s
- [x] Flag `FORWARD_ALL=1` que envía un evento por cada frame (para el Experimento 1)

**Fotos, métricas y despliegue**

- [x] Por cada evento: miniatura JPEG de 320 px como máximo, URL pedida a `/snapshots/url`, `PUT` a S3 y `s3_key` en el evento
- [x] `/metrics` separa recibidos, enviados, fallidos, pendientes y descartados. Los fallidos ya no cuentan como invocaciones evitadas
- [x] Anunciar el nodo por mDNS (`_fogcv._tcp`, con la librería `zeroconf`)
- [x] Usar GPU (CUDA) si existe; si no, el modelo exportado a ONNX en CPU
- [x] `Dockerfile` y `docker-compose.yml`; versiones fijas en `requirements.txt`
- [x] Tests unitarios del filtro y de la cola, sin cámara ni AWS. `test_local.py` pasa a `tests/` y lee su configuración del `.env`

**Hecho cuando:**
- con internet cortado 60 s no se pierde ningún evento: todos llegan a DynamoDB al volver la conexión;
- una escena quieta no genera eventos aparte del latido;
- dos laptops con distinto `FOG_NODE_ID` aparecen en `GET /nodes`.

**Notas de entrega:**
- Implementado en `fog_gateway/` (`config.py`, `detector.py`, `event_filter.py`, `queue_store.py`, `aws_client.py`, `mdns.py`, `main.py`, `Dockerfile`, `docker-compose.yml`, `requirements.txt`).
- Verificación unitaria: `ruff check .` y `pytest fog_gateway/tests/` (`8/8` passing) con `test_filter.py` y `test_queue.py`.
- Verificación end-to-end contra `fogcv-dev` (`us-east-1`): estabilidad 3 frames, miniatura JPEG (`<=320 px`) subida vía `POST /snapshots/url` + `PUT` a S3, evento encolado en `cola.db` y persistido en `fogcv-dev-eventos` (`s3_key` + `foto_url` verificados en `GET /events`).
- Cierre del 04/12/2026 (Sergio), tras probar el fog contra `fogcv-dev` con dos nodos (`fog-sergio-01` y `fog-sergio-02`, GPU CUDA):
  - **Corrección al fog** (PR #12): pausa global de 60 s ante 403/429 sin gastar intentos y espera exponencial con jitter; si la foto falla 3 veces, el evento se manda sin `s3_key`; un solo `node_heartbeat` pendiente en la cola; SQLite en modo WAL; FPS real en una ventana de 10 s; `FOG_NODE_ID` por defecto según el equipo; mDNS registrado en un hilo; modelo precalentado al arrancar (el primer frame tardaba 4,3 s); `onnx` fijado en `requirements.txt`; README y `.env.example` actualizados.
  - **Hecho cuando, comprobado el 04/12:**
    - corte de red de 60 s: 10 eventos generados, 10 en DynamoDB, 0 descartados, cola de 11 a 0 y DLQ en 0;
    - escena quieta: 2 eventos en 75 s (uno inicial y el latido a los 62 s);
    - dos nodos, `fog-sergio-01` y `fog-sergio-02`, en línea en `GET /nodes`;
    - foto subida y visible desde `foto_url` (HTTP 200).
  - **Tests:** 14 en `fog_gateway/tests/` y 100 en total, todos en verde.
  - **Integración:** el PR #10 entró directo a `main`; `develop` y `main` se alinearon con los PR #12 y #13.

---

## Fase 5 — Migración y baja del prototipo

**Objetivo:** que todo use la nube nueva y desaparezca la API abierta.

**Requisitos:** Fase 4 (el fog ya envía a la API nueva).

- [x] Prueba de punta a punta celular → fog → API nueva → DynamoDB
- [x] Confirmar que los eventos del prototipo ya están exportados (Fase 0)
- [x] Borrar los recursos creados a mano:
  - la API `fog-serverless-api`
  - la Lambda `fog-events-handler`
  - el rol `fog-events-handler-role-*` y su política
  - la tabla `fog_detections`
  - el log group `/aws/lambda/fog-events-handler`
- [x] Borrar `cloud_aws/lambda_function.py` y actualizar `cloud_aws/README.md`

**Hecho cuando:** la URL antigua ya no responde y no queda en la cuenta ningún recurso del prototipo.

**Notas de entrega:**

*Cierre del 04/12/2026 (Sergio):*

- **Prueba de punta a punta** con un Samsung A56 (app `edge_android`, `device_id` `edge-android-01`) → fog `fog-sergio-01` (RTX 4060, CUDA) → `fogcv-dev`:
  - 292 frames recibidos (7,4 MB) y 30 KB enviados a la nube: 99,6 % menos ancho de banda; inferencia media de 56 ms en el fog;
  - eventos con `person` al 76-90 %, `low_confidence` (silla, mesa) y `scene_cleared`, todos con foto en S3 (`foto_url` responde 200);
  - `fog-sergio-01` en línea en `GET /nodes`, 0 descartados y DLQ en 0.
- **Respaldo** antes de borrar: `fog_detections` tenía 68 filas, igual que `experiments/linea_base/eventos_prototipo.json`. Respaldo de DynamoDB `fog-detections-final-20261204` (AVAILABLE); se borra en la Fase 10.
- **Recursos borrados** el 04/12/2026 por el usuario IAM `Sergio`: API HTTP `fog-serverless-api` (`hmzr0nrpoh`), Lambda `fog-events-handler`, log group `/aws/lambda/fog-events-handler`, rol `fog-events-handler-role-aqqftsie` con su política inline `DynamoDBFogDetectionsAccess` y la política `AWSLambdaBasicExecutionRole-6e193c09-...`, y la tabla `fog_detections`. La URL vieja tuvo 1 petición en las 24 h previas (03/12).
- **Hecho cuando:** la URL vieja ya no resuelve (DNS) y `get-apis`, `get-function`, `describe-table`, `list-roles` y `describe-log-groups` no devuelven nada del prototipo. `fogcv-dev` sigue en `UPDATE_COMPLETE`.
- **Repo:** se borró `cloud_aws/lambda_function.py` y se reescribió `cloud_aws/README.md` con las tres Lambdas (PR #14).
- **Para las fases siguientes (visto en la prueba real):**
  - `CONF_THRESHOLD` = 0,25 deja pasar falsos positivos (un "cell phone" por unos lentes, silla al 25 %). Probar 0,40. COCO no tiene la clase "lentes".
  - El filtro exige la misma cuenta 3 frames seguidos: en un pasillo con gente en movimiento no genera eventos. Revisar en la Fase 9.
  - `invocations_avoided_pct` cuenta los latidos del nodo: reiniciar el fog antes de medir (Fase 9).
  - La app usa `device_id` fijo y una URL de ejemplo; con señal Wi-Fi débil el celular se pasa a datos móviles y pierde el fog (Fase 7).

---

## Fase 6 — Línea base en la nube

**Objetivo:** tener detección en la nube para comparar "fog vs nube" con datos reales y para el modo sin fog de la app.

**Requisitos:** Fase 2. Se recomienda tener aprobado el aumento de cuota de Lambda.

Carpeta: `cloud_aws/inferir_nube/`

- [x] `Dockerfile` con YOLOv8n en ONNX y `onnxruntime`. Devuelve lo mismo que el `/infer` del fog
- [x] Script `infra/subir-imagen.ps1` / `.sh`: construye la imagen, la etiqueta con el commit actual (`git rev-parse --short HEAD`) y la sube al ECR del bootstrap
- [x] En la plantilla, parámetro `EtiquetaInferirNube`, vacío por defecto. Si está vacío, la función no se crea (condición de CloudFormation), así `dev` se sigue desplegando aunque todavía no exista la imagen
- [x] La función: imagen de contenedor, 2048 MB y timeout 30 s
- [x] Orden al cambiar la imagen:
  1. correr `subir-imagen`;
  2. poner la etiqueta nueva en `infra/parametros/dev.json`;
  3. abrir el PR; al fusionarse, el despliegue automático usa esa etiqueta.
- [x] Ruta `POST /infer` en la API: recibe el JPEG binario (`image/jpeg` registrado como tipo binario) y exige API key
- [ ] Opcional: guardar cada frame como evento, para que el costo de "solo nube" del Experimento 1 incluya también la escritura
- [x] Medir y anotar el arranque en frío; el Experimento 2 lo reporta aparte

**Hecho cuando:** un `curl` con un JPEG a `POST /infer` devuelve las mismas clases que el fog para la misma imagen (por ejemplo, `bus.jpg`), y el tiempo de respuesta en caliente queda anotado.

**Notas de entrega:**

*Cierre del 04/12/2026 (Jhonatan), rama `feature/cloud-inferir-nube`:*

- **Código:**
  - `cloud_aws/inferir_nube/`: `app.py` (handler, `inferir_nube.app.handler`), `yolo_onnx.py` y `Dockerfile`. La imagen solo lleva `onnxruntime`, OpenCV y numpy (861 MB). Torch y ultralytics se usan en la primera etapa del `Dockerfile` para exportar el modelo, como hace el fog, y no quedan en la imagen.
  - `yolo_onnx.py` replica el pre y posproceso de ultralytics: letterbox 640, umbral 0,25, NMS por clase con IoU 0,7. Con `bus.jpg` y `zidane.jpg` da las mismas clases, confianzas y cajas que `YOLO("yolov8n.onnx").predict()`.
  - En `infra/template.yaml`: el parámetro `EtiquetaInferirNube` (vacío por defecto) y la condición `HayInferirNube`, de la que dependen la Lambda, su rol, su log group de 7 días, `POST /infer` y su permiso. `image/jpeg` queda como tipo binario de la API y `ApiDespliegueV2` pasó a `ApiDespliegueV3`.
  - La key `lectura` puede usar `POST /infer` con un límite de 5 peticiones/s (picos de 10), porque la app la necesita en modo sin fog. El resto de sus límites sigue igual.
  - `infra/subir-imagen.sh` / `.ps1`, `infra/probar-fase6.sh`, el contrato en [`docs/api.md`](docs/api.md) y la explicación en `infra/README.md` y `cloud_aws/README.md`.
- **Respuesta de `POST /infer`:** los campos de `docs/api.md` (`detections`, `counts`, `frame_width`, `frame_height`, `latency_ms`) más `device_id` y `arranque_en_frio`. La primera respuesta de cada contenedor trae además `carga_modelo_ms`.
- **Tests:** 119 en total (19 nuevos en `test_inferir_nube.py`): pre y posproceso con salidas sintéticas, el handler con un detector falso y que la plantilla deje todo lo de esta fase bajo la condición. `requirements-dev.txt` agrega `numpy` y `opencv-python-headless`.
- **Imagen:** `8a9a293`, subida con `bash infra/subir-imagen.sh` desde AWS CloudShell. La etiqueta está en `infra/parametros/dev.json`.
- **Despliegue:** `fogcv-dev` actualizado con `bash infra/desplegar.sh dev` desde la rama, con el usuario IAM `Jonathan` desde CloudShell (`UPDATE_COMPLETE`, se conservó la suscripción de correo).
- **Verificación** con `bash infra/probar-fase6.sh dev`, **8 de 8 en verde**: `bus.jpg` devuelve `{"bus": 1, "person": 4}`, igual que el fog; `200` con las keys `fog` y `lectura`; `403` sin key; `400` con un cuerpo que no es una imagen y con `Content-Type: application/json`. `bash infra/probar-fase3.sh dev` siguió en verde después del despliegue y la DLQ quedó en 0.
- **Tiempos** (desde CloudShell, misma región, con `bus.jpg` de 810×1080):
  - **En caliente:** respuesta completa con mediana de 215–240 ms (de 204 a 270 ms). La inferencia dentro de la Lambda (`latency_ms`) tiene una mediana de 163–183 ms: en el fog con GPU es de 56 ms (Fase 5) y en una CPU local, de unos 85 ms.
  - **Arranque en frío** (contenedor nuevo): fase de inicio de 0,9 a 1,2 s, de los que 0,40–0,45 s son la carga del modelo. La primera respuesta completa tarda de 1,75 a 1,95 s. Memoria usada: 207 MB de 2048.
  - **Primer arranque tras subir una imagen nueva:** la fase de inicio superó el límite de 10 s de Lambda (AWS todavía no tenía la imagen en caché) y la petición tardó 8,6 s más. Para el Experimento 2: después de cada despliegue, mandar una petición de calentamiento antes de medir y no contarla.
- **Problemas conocidos:**
  - Justo después de desplegar, la primera petición con la key `fog` recibió `403`: el plan de uso tarda unos segundos en aplicarse a la etapa nueva. A los pocos segundos responde `200`.
  - Construir la imagen necesita unos 6 GB libres de disco (torch, solo para exportar el modelo). En CloudShell, si falla con *no space left on device*, liberar espacio con `docker system prune -af` y volver a correr el script.
- **Cuota de Lambda:** el aumento pedido en la Fase 0 ya está aprobado: la cuenta admite 1000 ejecuciones simultáneas (visto en Service Quotas el 04/12/2026).
- **No se hizo el paso opcional** de guardar cada frame como evento. Si el Experimento 1 lo necesita, se agrega en la Fase 9.
- **Datos de prueba:** ninguno nuevo en la tabla: `POST /infer` no escribe. `probar-fase3.sh` dejó otro evento `prueba-fase3` (se borra solo a los 30 días).

---

## Fase 7 — App Android

**Objetivo:** pasar de una demo de una pantalla a una app de cuatro pantallas.

**Requisitos:** Fases 3 y 4; el modo sin fog necesita la Fase 6.

Carpeta: `edge_android/`

**Base**

- [x] Agregar el Gradle wrapper al repo, para compilar desde la terminal y en el CI
- [x] Sacar del código la URL de la API y la key `lectura`: `local.properties` → `BuildConfig` (con `buildFeatures { buildConfig = true }`)
- [x] Corregir:
  - `deviceId` configurable;
  - que el FPS del README coincida con el código;
  - leer la URL y actualizar las cajas solo en el hilo principal.
- [x] Medir el tiempo de ida y vuelta celular → fog → celular y mostrarlo (lo usa el Experimento 2)

**Pantallas**

- [x] Navegación inferior con 4 pantallas: Cámara, Historial, Alertas y Ajustes
- [x] **Cámara:** lo actual + estado del nodo (conectado, latencia) + botón de captura manual
- [x] **Historial:** `GET /events?device_id=` con la foto (`foto_url`) y filtros por fecha y clase
- [x] **Alertas:** `GET /events?alert=1`, consultado cada pocos segundos mientras la app está abierta
- [x] **Ajustes:** `device_id`, nodo fog, FPS y calidad JPEG, guardados con DataStore

**Conexión**

- [x] Descubrir el nodo por mDNS (`NsdManager`); escribir la IP a mano solo si falla
- [x] **Modo sin fog:** si el nodo no responde, avisar y enviar los frames a `POST /infer` de la nube (Fase 6)
- [x] Probar en al menos 2 celulares distintos

**Hecho cuando:**
- la app encuentra sola la laptop;
- muestra el historial con fotos;
- al apagar el fog pasa a modo sin fog y sigue mostrando cajas.

**Notas de entrega:**
- Implementado en `edge_android/` con Gradle Wrapper (`8.7`), `BuildConfig` desde `local.properties` (`AWS_API_URL`, `AWS_API_KEY_LECTURA`), DataStore (`AppSettings.kt`), `NsdManager` (`MdnsDiscovery.kt`), respaldo en nube (`AwsApiClient.kt`) y 4 pantallas (`CameraFragment`, `HistoryFragment`, `AlertsFragment`, `SettingsFragment`).
- Mejoras de Diego (probadas en un Galaxy J6: fog ~61–117 ms de ida y vuelta, nube ~418 ms): vuelta automática al fog cada 10 s con `GET /health`, peticiones al fog atadas al Wi-Fi (`WifiNetwork.kt`), `device_id` propio por celular, log CSV `FogRTT` para el Experimento 2 e íconos propios en la navegación.
- Verificación: `./gradlew assembleDebug` y `./gradlew testDebugUnitTest` (`BUILD SUCCESSFUL`), instalación por `adb` y pruebas de flujo completo Edge → Fog → AWS y modo sin Fog.

---

## Fase 8 — Panel web

**Objetivo:** mostrar el sistema funcionando a quien supervisa todos los nodos, y que en la demo se vea en vivo lo que el proyecto afirma: que el fog ahorra nube y que la parte serverless está trabajando (D12).

**Requisitos:** Fase 3 para las vistas; Fase 4 para el ahorro en vivo. Los resultados de los experimentos llegan con la Fase 9.

Carpetas: `panel/`, `infra/` (publicación y dashboard), `fog_gateway/` (métricas del latido)

**Base**

- [x] Sitio estático (HTML + JS, sin frameworks ni compilación) que lee la URL de la API y la key `lectura` de un `config.js`. `config.js` se genera al desplegar a partir de los `Outputs` del stack y nunca va al repo
- [x] Actualización automática cada 10 s, en pausa cuando la pestaña no está visible: la key `lectura` tiene 20 000 peticiones al día, compartidas con la app
- [x] Publicación al bucket `panel` (`aws s3 sync`) incluida en `infra/desplegar`, con `reglas.json` copiado de `cloud_aws/`. `deploy-dev.yml` también se lanza cuando cambia `panel/**`

**Vistas**

- [x] **Arquitectura en vivo** (portada): el diagrama celular → fog → API Gateway → SQS → Lambda → DynamoDB / S3 / SNS, con un número vivo en cada pieza: nodos en línea, frames procesados en el fog, eventos de hoy, fotos y alertas
- [x] **En vivo:** eventos con foto, filtros por cámara, nodo y clase. El evento nuevo se resalta, con "hace N s"
- [x] **Nodos fog:** si está en línea, último latido, FPS, eventos pendientes en la cola y latencia (sale de `GET /nodes`). En un corte de red el nodo no puede latir: se ve envejecer su último latido y, al volver la conexión, los eventos encolados llegan juntos y el panel marca cuánto se retrasó cada uno
- [x] **Alertas:** reglas de `reglas.json`, alertas recientes y un aviso en pantalla cuando llega una nueva
- [x] **Fog vs nube:**
  - en vivo: frames recibidos frente a eventos enviados, invocaciones evitadas y ancho de banda ahorrado de cada nodo;
  - resultados: gráficas de los CSV de `experiments/resultados/` (Fase 9). Mientras no existan, la vista lo dice. El formato de los CSV se define aquí, en `panel/README.md`, para que la Fase 9 lo siga

**Ahorro del fog en vivo** (toca código de la Fase 4: avisar a Antony y Sergio)

- [x] El `node_heartbeat` manda también las cifras de ahorro que el fog ya calcula para `/metrics`: frames recibidos, eventos enviados, bytes del celular y hacia la nube, % de invocaciones evitadas y % de ancho de banda ahorrado. La nube no cambia: `metrics` ya acepta cualquier campo numérico
- [x] Documentar los campos nuevos del latido en [`docs/api.md`](docs/api.md) y cubrirlos en `fog_gateway/tests/`

**Métricas de la nube**

- [x] Dashboard de CloudWatch `fogcv-<env>` en `infra/template.yaml`: peticiones, latencia y errores de API Gateway; invocaciones, duración, errores y throttles de cada Lambda; mensajes en la cola y en la DLQ; escrituras en DynamoDB
- [x] Permiso para crear dashboards `fogcv-*` en el rol de despliegue (`infra/bootstrap.yaml`), desplegado con credenciales de administrador

**Hecho cuando:**
- el panel publicado en S3 muestra eventos reales de `dev` con su foto y el estado de las laptops conectadas;
- con un fog corriendo, la vista Fog vs nube muestra su ahorro en vivo;
- el dashboard `fogcv-dev` muestra el tráfico de esa misma prueba.

**Notas de entrega:**

*Cierre del 05/12/2026 (Yamil), rama `feature/panel-web`:*

- **Código:**
  - `panel/`: sitio estático sin frameworks ni compilación, con 5 vistas por `#hash` (Arquitectura en vivo, En vivo, Nodos fog, Alertas y Fog vs nube) y modo claro y oscuro. Refresca cada 10 s con 2 peticiones y se pausa con la pestaña oculta o tras 1 h sin uso. Todo dato de la API entra al DOM como texto.
  - `infra/publicar-panel.sh` / `.ps1`: arman `infra/.build/panel-<env>/` con `config.js` (URL de la API y key `lectura`, que nunca van al repo), `reglas.json` y `resultados/`, y lo suben con el tipo de cada archivo explícito y `Cache-Control: no-cache`. Tienen `--dryrun`. `infra/desplegar` los llama al final de `dev` y `prod`, y `deploy-dev.yml` también corre cuando cambian `panel/**` o `experiments/resultados/**`.
  - Fog (código de la Fase 4): el latido manda 8 cifras de ahorro más (ver [`docs/api.md`](docs/api.md#latido-del-nodo)). `bytes_to_cloud` ahora también cuenta las fotos subidas a S3, así que la reducción de ancho de banda de `/metrics` baja a su valor real.
  - `infra/template.yaml`: dashboard `fogcv-<env>` con 14 gráficos (API Gateway, Lambda, SQS, DynamoDB y SNS; `inferir_nube` solo con `HayInferirNube`) y la salida `DashboardUrl`. `infra/bootstrap.yaml`: permiso `dashboard/fogcv-*` y `cloudwatch:ListDashboards` para el rol de despliegue.
  - El formato de los CSV de la Fase 9 está en `panel/README.md`.
- **Tests:** 2 nuevos en `fog_gateway/tests/test_queue.py` (las cifras del latido y los bytes de la foto). Pasan los 16 del fog, los 18 de `test_contrato.py` (con `docs/ejemplos/latido_nodo.json` ampliado), `ruff` y `cfn-lint`. Los tests de las Lambdas no se corrieron en local porque `moto` no se instala en Windows (ruta demasiado larga); los corre el CI.
- **Despliegue (05/12/2026, perfil `fogcv` de Yamil):**
  - `fogcv-bootstrap`: antes se comparó la plantilla desplegada con la del repo y solo cambiaba el permiso nuevo.
  - `fogcv-dev`: desplegado desde la rama con `bash infra/desplegar.sh dev` (`UPDATE_COMPLETE`), después de confirmar que `develop` no tenía cambios de `infra/` ni `cloud_aws/` que la rama no trajera. Creó el dashboard y publicó el panel.
- **Verificación:**
  - Panel publicado: todos sus archivos responden `200` con su tipo (`text/javascript` en los módulos) y `no-cache`. Muestra los eventos reales de `dev` con su foto, los 5 nodos (ninguno en línea en ese momento), la regla de alerta y la alerta de prueba de la Fase 2.
  - Las 5 vistas se revisaron en Chrome en modo claro, en oscuro y a 375 px. Fog vs nube se probó además con nodos y CSV de prueba en local, que no se publicaron.
  - Dashboard `fogcv-dev`: 14 gráficos, con las 4 Lambdas.
  - **Prueba con un fog real (05/12/2026, 13:50–14:05, hora de Perú),** con `develop` ya fusionado (PR #24): Sergio encendió `fog-sergio-01` con un celular apuntando a la escena.
    - Nodos fog: `fog-sergio-01` en línea, latido cada 30 s, inferencia media de 23,8 ms. Los nodos con un fog anterior aparecen sin cifras de ahorro.
    - Fog vs nube: **92,4 % de invocaciones evitadas** (381 frames, 29 llamadas a la nube) y **98,5 % de ancho de banda ahorrado** (subieron 112 KB en vez de 7,2 MB, fotos incluidas).
    - Arquitectura y En vivo: los eventos nuevos iluminaron su recorrido y aparecieron con su foto (de 13 a 30 eventos en 24 h).
    - Dashboard `fogcv-dev`, en ese mismo intervalo: 195 peticiones a la API, 54 mensajes en la cola y 54 invocaciones de `procesar_eventos` sin errores, 14 fotos (`snapshot_url`), 17 escrituras en la tabla de eventos y la DLQ vacía.
    - No se probó el corte de red, que era opcional: queda para el Exp. 4 de la Fase 9.
  - Después de la prueba, la columna "Eventos enviados" de Nodos fog pasó a llamarse "Llamadas a la nube", como en Fog vs nube: cuenta eventos, latidos y reintentos.
- **Problemas conocidos:**
  - El sitio web de S3 solo sirve por `http://`. El navegador lo marca como "No seguro" y, con *usar siempre conexiones seguras*, muestra un aviso antes de abrirlo. Chrome en modo headless no lo abre si no se le pasa `--disable-features=HttpsUpgrades`.
  - Los contadores de ahorro de cada fog empiezan al arrancar el proceso y vuelven a 0 si se reinicia. Un fog anterior a esta rama no los manda, y la vista lo indica.
  - Con la cámara apagada, el fog sigue latiendo y cada latido cuenta como llamada a la nube (2 por minuto), así que el % de invocaciones evitadas baja despacio. En la prueba pasó de 92,4 % a 86,1 % en los 12 minutos siguientes, con el celular ya apagado (381 frames, 53 llamadas). Para la demo: mostrar el panel con la cámara encendida, o reiniciar el fog justo antes.
  - Si se fusiona en `develop` otro PR antes que este, el CI despliega la plantilla sin el dashboard y lo borra hasta que este PR se fusione.

---

## Fase 9 — Experimentos

**Objetivo:** medir lo que el proyecto afirma, de forma reproducible.

**Requisitos:** Fases 4, 6 y 8.

Carpeta: `experiments/`

**Preparación**

- [x] Grabar 3 videos: escena quieta, persona que entra y sale, varias personas. Anotar a mano los cambios reales de cada uno: es la verdad de referencia
- [x] `experiments/correr.py`: manda un video al fog o a la nube como si fuera la cámara, con FPS y número de flujos configurables, y guarda un CSV

**Experimentos**

- [x] **Exp. 1 — Fog vs nube:** se comparan tres modos:
  - el filtro del fog;
  - reenviar todo (`FORWARD_ALL`);
  - solo nube (Fase 6).

  Se mide: invocaciones, bytes subidos y costo estimado por hora.
- [x] **Exp. 2 — Latencia:** edge → fog → respuesta frente a edge → nube → respuesta. Se mide la media y el p95; los arranques en frío se reportan aparte
- [x] **Exp. 3 — Calidad del filtro:** eventos por minuto y cambios reales perdidos, comparados con el prototipo (un evento cada ~4,2 s)
- [x] **Exp. 4 — Corte de red de 60 s:** eventos encolados, eventos perdidos (meta: 0) y tiempo hasta resincronizar
- [x] **Exp. 5a — Carga sobre el fog:** 1, 2 y 4 flujos a la vez; se mide los FPS atendidos y la latencia
- [x] **Exp. 5b — Ráfaga hacia la nube:** varios nodos simulados; en CloudWatch (dashboard `fogcv-dev` de la Fase 8) se mide la profundidad de la cola SQS, las Lambdas rechazadas y la DLQ
- [x] Resultados en `experiments/resultados/*.csv`, con el formato de `panel/README.md`, y sus gráficas (también en la vista Fog vs nube del panel)

**Hecho cuando:** hay CSV y gráficas de los 5 experimentos, y cada uno se repite con un comando documentado en `experiments/README.md`.

**Notas de entrega:**

*Cierre del 06/12/2026 (Sergio), rama `feature/experimentos`:*

- **Código:** en `experiments/`.
  - `correr.py`: manda un video al fog o a `POST /infer` de la nube como la app (JPEG por frame, FPS y flujos configurables) y guarda un CSV por frame.
  - Un script por experimento: `exp1_fog_vs_nube.py`, `exp2_latencia.py`, `exp3_calidad_filtro.py`, `exp4_corte_red.py` (con `proxy_corte.py`), `exp5a_carga_fog.py` y `exp5b_rafaga_nube.py`.
  - `experiments/README.md`: el comando de cada experimento, lo que hay que preparar y los resultados de esta corrida.
  - `videos/referencia.csv`: los cambios reales de cada video. Los 3 videos (`quieta`, `entra_sale` y `varias`, verticales, 149 s en total) **no están en el repo**: aparecen personas y el repo es público, así que se comparten por Drive (`experiments/videos/*.mp4` está en `.gitignore`).
- **Resultados** (`experiments/resultados/*.csv`, formato de `panel/README.md`; el panel los grafica al publicarse):
  - **Exp. 1:** con los mismos 748 frames, el fog hizo 16 invocaciones y subió 110 KB; reenviar todo, 748 y 4,4 MB; solo nube, 748 y 23,7 MB. Costo estimado por hora: USD 0,006, 0,27 y 0,16. Es una estimación con los precios públicos de us-east-1 (ver el inicio de `exp1_fog_vs_nube.py`).
  - **Exp. 2:** fog, media 32,3 ms y p95 36,3 ms; nube, media 300,6 ms y p95 317,3 ms, con 1 arranque en frío de 1 829 ms aparte. Medido desde la laptop del fog.
  - **Exp. 3:** con 12 cambios reales, el prototipo dio 6,44 eventos/min, 1 perdido y 5 falsos; el fog, 5,23 eventos/min, 1 perdido y 2 falsos.
  - **Exp. 4:** 3 corridas de 60 s sin internet: 11 eventos encolados cada una, **0 perdidos**, resincronización de 31 a 54 s.
  - **Exp. 5a:** con 1, 2 y 4 flujos el fog atiende los 5, 10 y 20 FPS pedidos, con latencia media de 38, 44 y 66 ms (p95 de 35, 55 y 97 ms).
  - **Exp. 5b:** la API rechaza con 429 lo que pasa de ~25 eventos/s (plan `fog`: 20/s y ráfagas de 40). Con 20 nodos simulados: 1 504 aceptados, 7 874 rechazados, cola máxima de 22 mensajes, 0 Lambdas rechazadas y 0 en la DLQ.
- **Cómo se midieron las cosas (para el informe):**
  - **Prototipo del Exp. 3:** es una simulación, el mismo fog con `STABILITY_FRAMES=1`. No son los datos reales del 30/11 (un evento cada ~4,2 s con el celular en vivo): con 3 videos de una habitación y cámara fija la diferencia es menor.
  - **Exp. 3:** no cuentan los latidos, los eventos de los primeros 2 s ni los cambios de los últimos 2 s del video; un cambio está detectado si hay un evento a ±2 s.
  - **Exp. 4:** sin permisos de administrador no se pudo usar el firewall. El corte se simula con un proxy local por el que el fog manda su tráfico a AWS: rechaza las conexiones de inmediato, no pierde paquetes en silencio.
  - **Exp. 5b:** el límite que aparece es el de la API, no el de la cola ni el de las Lambdas, que no se llegaron a saturar. El primer intento del script falló al leer CloudWatch (sin datos mientras la cola está inactiva); se corrigió y los números de este CSV se sacaron de CloudWatch con las mismas funciones, sin repetir la ráfaga.
- **Problemas conocidos:**
  - La resincronización tras un corte tarda hasta 54 s por el backoff del fog (2, 4, 8… hasta 60 s). Se acortaría reiniciando la espera cuando una petición vuelve a funcionar; no se cambió el código de la Fase 4.
  - Los videos son pocos y de una sola escena; el filtro con gente en movimiento en un pasillo (Fase 4) sigue sin medirse.
  - El modo `nube` del Exp. 1 no incluye guardar cada frame como evento (el paso opcional de la Fase 6 no se hizo): su costo está subestimado.
  - El 5b hizo que la key `fog` llegara a su límite: mientras corre, un fog real puede recibir 429 (se reintenta solo).
- **Datos de prueba:** eventos con `device_id` `exp-prueba-*`, `exp1-*`, `exp3-*`, `exp4-*` y `exp5b-*` en `dev` (se borran solos a los 30 días). Nada que limpiar a mano.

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
- [ ] Durante la prueba, el panel (Arquitectura en vivo y Fog vs nube) y el dashboard de CloudWatch muestran el tráfico en tiempo real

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
| Se filtra la contraseña de un administrador (sin MFA, D9) | Control total de la cuenta y gastos a la tarjeta del dueño | Contraseñas fuertes y no compartidas; alerta de presupuesto (Fase 1); quitar el acceso a la consola a quien no la use |
| La laptop no tiene GPU | Menos FPS de los esperados | Modelo en ONNX y bajar la entrada a 320×320 |
| La red de la universidad bloquea celular ↔ laptop o el mDNS | La app no llega al fog | Hotspot del celular o router propio; IP a mano en Ajustes |
| Alguien cambia algo en la consola | GitHub y AWS dejan de coincidir | Todo por CloudFormation; detectar diferencias con `aws cloudformation detect-stack-drift` |
| Varias personas despliegan a la vez | Cambios que se pisan | `dev` solo se despliega desde GitHub Actions |
| Gasto inesperado | Cargo a la tarjeta del dueño de la cuenta | Presupuesto con alertas (Fase 1); destruir todo al terminar |
| La key `lectura` queda visible en el panel y en el APK | Alguien la usa | Plan de uso con límites bajos y sin escritura (Fase 2) |

---

## Anexo A — Contrato de la API

Desde la Fase 0 el contrato vive en [`docs/api.md`](docs/api.md), que es la fuente oficial. Los cambios se hacen ahí, por pull request y avisando al grupo.
