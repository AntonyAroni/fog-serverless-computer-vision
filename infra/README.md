# Infraestructura (CloudFormation)

Toda la nube del proyecto se crea desde aquí. Nada se crea a mano en la consola: ver las reglas en [`PLAN_DE_TRABAJO.md`](../PLAN_DE_TRABAJO.md#prohibido).

| Archivo | Qué es |
|---|---|
| `bootstrap.yaml` | Stack `fogcv-bootstrap`: bucket de artefactos, ECR `fogcv-inferir-nube`, presupuesto mensual y rol de despliegue de GitHub (OIDC). Se crea **una sola vez** por cuenta. |
| `template.yaml` | Stack de la aplicación, `fogcv-dev` o `fogcv-prod`: tablas, cola con DLQ, alertas SNS, alarma, buckets, la API, las Lambdas y el dashboard de CloudWatch. |
| `parametros/<ambiente>.json` | Parámetros que no son secretos, como lista de `"Clave=Valor"`. |
| `desplegar.ps1` / `.sh` | Crea o actualiza un stack. En `dev` y `prod`, al final publica el panel. |
| `destruir.ps1` / `.sh` | Vacía los buckets y borra un stack. |
| `obtener-api-key.ps1` / `.sh` | Imprime el valor de una API key para copiarla al `.env`. |
| `publicar-panel.ps1` / `.sh` | Arma el panel web con su `config.js` y lo sube al bucket `panel` del stack (Fase 8). |
| `probar-fase2.ps1` | Verifica la Fase 2 contra un stack desplegado. |
| `probar-fase3.sh` | Verifica la Fase 3 contra un stack desplegado. |
| `subir-imagen.ps1` / `.sh` | Construye la imagen de la Lambda `inferir_nube` y la sube al ECR (Fase 6). |
| `probar-fase6.sh` | Verifica la Fase 6 contra un stack desplegado. |

## Antes de empezar

1. AWS CLI v2 y el perfil `fogcv` configurado (ver la incorporación en el plan).
2. Un `.env` en la raíz del repo, copiado de `.env.example`, con `CORREO_ALERTAS`. El correo nunca va al repo porque es público.

Los scripts usan el perfil `fogcv` (o el de `AWS_PROFILE`) y la región `us-east-1` (o la de `AWS_REGION`). En Windows funcionan los dos: `.ps1` desde PowerShell y `.sh` desde Git Bash.

## Desplegar

```powershell
.\infra\desplegar.ps1 dev          # PowerShell
```
```bash
bash infra/desplegar.sh dev        # Git Bash, Linux o macOS
```

- **Crea** el stack si no existe y lo **actualiza** si ya existe. Si no hay cambios, termina sin error.
- Normalmente no hace falta correrlo: al fusionar un PR en `develop` que toca `infra/`, `cloud_aws/`, `panel/` o `experiments/resultados/`, GitHub Actions despliega `dev` solo (`.github/workflows/deploy-dev.yml`).
- Después del stack **publica el panel** (`publicar-panel`): ver abajo.
- Al terminar imprime las **salidas** del stack: nombres de tablas, URL de la cola, buckets, etc. Para verlas otra vez:
  ```bash
  aws cloudformation describe-stacks --stack-name fogcv-dev --query "Stacks[0].Outputs" --output table --profile fogcv
  ```
- Cada vez que el stack se crea desde cero, AWS manda un correo para **confirmar la suscripción** a las alertas. Hay que aceptarlo; los correos de stacks anteriores ya no sirven.

`prod` se despliega igual (`desplegar.ps1 prod`), pero solo en la Fase 10.

## Publicar el panel

`desplegar` lo hace solo al final. Para publicar solo el panel, sin tocar el stack:

```powershell
.\infra\publicar-panel.ps1 dev            # -DryRun: muestra qué subiría y qué borraría, sin tocar el bucket
```
```bash
bash infra/publicar-panel.sh dev            # --dryrun: lo mismo
```

- Arma `infra/.build/panel-<ambiente>/` con `index.html`, `css/` y `js/` de `panel/`, más:
  - `config.js`, con la URL de la API (salida `ApiUrl`) y la key `lectura`. Se genera aquí y **nunca va al repo**;
  - `reglas.json`, copiado de `cloud_aws/`;
  - `resultados/`, con los CSV de `experiments/resultados/` y su `indice.json`.
- Lo sube al bucket `panel` con el tipo de cada archivo explícito y `Cache-Control: no-cache`, y borra del bucket lo que ya no existe.
- La dirección del panel es la salida `PanelUrl`. En el CI no se imprime: la página trae la key `lectura`.

## Dashboard de CloudWatch

El stack crea el dashboard `fogcv-<ambiente>` (Fase 8). Su dirección es la salida `DashboardUrl` y se abre con una sesión en la consola de AWS. Muestra minuto a minuto el recorrido de un evento:

| Fila | Gráficos |
|---|---|
| API Gateway | peticiones, latencia (media y p95), errores 4xx y 5xx |
| Lambda | invocaciones, tiempo medio, errores y *throttles* de cada función (`inferir_nube` solo si está desplegada) |
| SQS | mensajes esperando y en proceso, mensajes que entran y salen, mensajes en la DLQ |
| DynamoDB y SNS | escrituras y lecturas de las tablas `eventos` y `nodos`, alertas publicadas |

Lo usa la demo y el Exp. 5b (Fase 9). Para que GitHub Actions pueda crearlo, el rol de despliegue necesita el permiso `dashboard/fogcv-*`, que se agregó a `bootstrap.yaml` en la Fase 8. **Por eso el bootstrap se vuelve a desplegar antes de fusionar ese cambio en `develop`**; si no, el despliegue automático falla por falta de permisos y el stack vuelve atrás.

## Destruir

```powershell
.\infra\destruir.ps1 dev           # pide escribir fogcv-dev para confirmar; -Si para no preguntar
```
```bash
bash infra/destruir.sh dev         # --si para no preguntar
```

Borra **todos los datos** del ambiente: vacía los buckets y borra el stack. En `prod` las tablas tienen protección contra borrado, así que falla a propósito.

## El bootstrap

Ya está desplegado (03/12/2026). Solo se vuelve a correr si cambia `bootstrap.yaml` o `parametros/bootstrap.json`, y siempre con credenciales de administrador: el CI no puede tocarlo.

```powershell
.\infra\desplegar.ps1 bootstrap
```

- **Presupuesto** `fogcv-mensual`: USD 10 al mes, avisa por correo al 50 % y al 80 %. Cuenta el gasto real, sin descontar los créditos (si no, las alertas no saltarían mientras queden créditos).
- **Rol `fogcv-github-despliegue`**: solo lo pueden asumir los workflows de este repo que corren en `develop` o `main`. Puede desplegar los stacks `fogcv-dev` y `fogcv-prod`, pero no puede modificarse a sí mismo, ni tocar el bootstrap, el presupuesto o los recursos del prototipo.
- **Cómo reconoce al repo:** GitHub lo identifica con los IDs fijos de la cuenta y del repo (`repo:AntonyAroni@82418212/fog-serverless-computer-vision@1477328521`). Ese valor está en `parametros/bootstrap.json` como `SujetoGitHub`. Sigue valiendo aunque se renombre el repo o la cuenta; si el código pasa a **otro** repo, hay que cambiarlo y volver a desplegar el bootstrap. El valor correcto lo da `https://api.github.com/repos/<dueño>/<repo>/actions/oidc/customization/sub` (campo `sub_claim_prefix`). Si no coincide, el workflow falla con *"Not authorized to perform sts:AssumeRoleWithWebIdentity"*.

## GitHub Actions

El despliegue automático necesita dos **secrets** del repo (*Settings → Secrets and variables → Actions → New repository secret*). Los crea alguien con permiso de administrador en el repo:

| Secret | Valor |
|---|---|
| `AWS_ROLE_ARN` | Salida `RolDespliegueArn` del stack `fogcv-bootstrap` |
| `CORREO_ALERTAS` | El correo de las alertas |

Son secrets y no variables porque los logs de Actions de un repo público son públicos, y GitHub solo oculta en los logs el valor de los secrets.

## Reglas para agregar recursos (Fase 2 en adelante)

El rol de GitHub solo puede crear recursos cuyo nombre empiece por `fogcv-dev-` o `fogcv-prod-`. Si no se cumple, el despliegue automático falla con `AccessDenied`. Para cumplirlo:

- Nombra los recursos con `!Sub fogcv-${Env}-<nombre>`, **o** no les pongas nombre: CloudFormation genera `fogcv-<env>-<RecursoLogico>-<sufijo>`. Esto vale también para los roles de IAM.
- Los log groups de las Lambdas: `/aws/lambda/fogcv-${Env}-<funcion>`.
- El código de una Lambda se indica con una ruta relativa a la plantilla, por ejemplo `Code: ../cloud_aws/procesar_eventos/`. `desplegar` la empaqueta y la sube al bucket de artefactos.
- Antes de abrir el PR, corre `cfn-lint infra/*.yaml` (está en `requirements-dev.txt`).
- **API Gateway no se vuelve a desplegar sola.** Si agregas o cambias rutas, métodos o respuestas, sube el número del recurso `ApiDespliegueV1` (→ `ApiDespliegueV2`) y su referencia en `ApiEtapa`. Si no, CloudFormation actualiza los métodos pero la etapa sigue sirviendo la versión anterior.
- **Plan de uso `lectura`:** al crear una ruta de escritura nueva (por ejemplo `POST /snapshots/url` en la Fase 3), agrégala en su `Throttle` con límite 0. Ojo: ese `Throttle` tiene dos ramas (con y sin `POST /infer`), y la ruta nueva va en las dos.

## API keys

Las API keys viven en API Gateway (D6). Para copiar una al `.env`:

```powershell
.\infra\obtener-api-key.ps1 dev fog        # AWS_API_KEY del fog
.\infra\obtener-api-key.ps1 dev lectura    # app y panel
```
```bash
bash infra/obtener-api-key.sh dev fog
```

La URL de `POST /events` es la salida `ApiEventosUrl` del stack.

## Probar la Fase 2

Con el stack desplegado:

```powershell
.\infra\probar-fase2.ps1 dev
```

Revisa los códigos de `POST /events` (202, 403, 400 y 429), que los eventos lleguen a la tabla, que la alerta quede marcada y que la DLQ esté vacía. El correo de la alerta se revisa a mano.

## Probar la Fase 3

Con el stack desplegado (necesita `curl` y `python3`; en Windows, desde Git Bash):

```bash
bash infra/probar-fase3.sh dev
```

Revisa `GET /events` (orden, filtro por `label`, `400` con `limit=abc`, `403` sin key), los `OPTIONS` de CORS, `GET /nodes` y el `429` de `POST /snapshots/url` con la key `lectura`. Luego pide una URL a `snapshot_url`, sube una foto de prueba, manda un evento con su `s3_key` y comprueba que `GET /events` lo devuelve con una `foto_url` que descarga la misma foto. Al final imprime esa `foto_url` para abrirla en el navegador (vale 5 minutos). Para probar con otra foto: `FOTO=ruta/foto.jpg bash infra/probar-fase3.sh dev`.

Deja en la tabla un evento con `device_id` = `prueba-fase3` y su foto en el bucket (se borran solos a los 30 días).

## Imagen de `inferir_nube` (Fase 6)

La Lambda `inferir_nube` es una imagen de contenedor en el ECR `fogcv-inferir-nube` del bootstrap. Se crea solo si el parámetro `EtiquetaInferirNube` tiene valor; vacío, el stack se despliega sin ella ni `POST /infer`.

Para cambiar la imagen, en este orden:

1. Haz commit de los cambios de `cloud_aws/inferir_nube/` y corre el script (necesita Docker; funciona en AWS CloudShell):
   ```bash
   bash infra/subir-imagen.sh        # Git Bash, Linux, macOS o CloudShell
   ```
   ```powershell
   .\infra\subir-imagen.ps1           # PowerShell con Docker Desktop
   ```
   Construye la imagen, la etiqueta con el commit actual (`git rev-parse --short HEAD`), la sube y al final imprime la línea para el paso 2. Si esa etiqueta ya está en ECR, no la vuelve a subir.
2. Pon esa línea (`"EtiquetaInferirNube=<commit>"`) en `infra/parametros/dev.json`.
3. Abre el PR. Al fusionarse, el despliegue automático de `dev` usa esa etiqueta.

Notas:

- El ECR conserva solo las **3 imágenes más recientes**. La etiqueta de `dev.json` debe ser una de ellas: si se borra, el siguiente despliegue falla al no encontrar la imagen.
- Si en un stack ya creado `EtiquetaInferirNube` pasa de vacía a tener valor, sube también `ApiDespliegueV<n>` (ver arriba): `POST /infer` aparece en ese momento y la etapa no la sirve hasta que se vuelve a desplegar la API. Cambiar solo la etiqueta, con la función ya creada, no lo necesita.
- `prod.json` no tiene la etiqueta: se agrega en la Fase 10.

## Probar la Fase 6

```bash
bash infra/probar-fase6.sh dev              # usa bus.jpg (lo descarga de los assets de ultralytics)
bash infra/probar-fase6.sh dev foto.jpg     # con otra imagen
```

Manda la imagen a `POST /infer` y comprueba que devuelve las mismas clases que el fog (4 `person` y 1 `bus` con `bus.jpg`), `200` con las keys `fog` y `lectura`, `403` sin key y `400` con un cuerpo que no es un JPEG. Luego mide 10 peticiones en caliente y muestra los arranques en frío de la última hora según CloudWatch (`Init Duration`).
