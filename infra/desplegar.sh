#!/usr/bin/env bash
# Crea o actualiza un stack de fogcv.
#
#   infra/desplegar.sh bootstrap   stack fogcv-bootstrap (una sola vez, con credenciales de administrador)
#   infra/desplegar.sh dev         stack fogcv-dev   (empaqueta y despliega infra/template.yaml, y publica el panel)
#   infra/desplegar.sh prod        stack fogcv-prod
#
# Parametros: infra/parametros/<ambiente>.json + CORREO_ALERTAS (variable de entorno o .env).
# Credenciales: en local, el perfil fogcv (o AWS_PROFILE); en el CI, las del rol OIDC.
set -euo pipefail

AMBIENTE="${1:-}"
case "$AMBIENTE" in
  bootstrap | dev | prod) ;;
  *) echo "Uso: $0 bootstrap|dev|prod" >&2; exit 1 ;;
esac

cd "$(dirname "$0")/.."
REGION="${AWS_REGION:-us-east-1}"

# En Windows (Git Bash), `aws` puede ser la CLI v1: se prefiere aws.exe, que es la v2.
AWS_CLI="${AWS_CLI:-$(command -v aws.exe || command -v aws || true)}"
[ -n "$AWS_CLI" ] || { echo "No se encontro la AWS CLI v2" >&2; exit 1; }

AWS_ARGS=(--region "$REGION")
if [ -z "${AWS_ACCESS_KEY_ID:-}" ]; then
  AWS_ARGS+=(--profile "${AWS_PROFILE:-fogcv}")
fi

# El correo no va en el repo: viene del entorno (CI) o del .env (local).
CORREO="${CORREO_ALERTAS:-}"
if [ -z "$CORREO" ] && [ -f .env ]; then
  CORREO="$(grep -E '^CORREO_ALERTAS=' .env | tail -n 1 | cut -d= -f2- | tr -d '\r"' || true)"
fi

# infra/parametros/<ambiente>.json es una lista de "Clave=Valor".
PARAMETROS=()
while IFS= read -r linea; do
  PARAMETROS+=("$linea")
done < <(grep -oE '"[A-Za-z0-9]+=[^"]*"' "infra/parametros/$AMBIENTE.json" | tr -d '"')

if [ "$AMBIENTE" = bootstrap ]; then
  [ -n "$CORREO" ] || { echo "Falta CORREO_ALERTAS (en el .env): el presupuesto lo necesita" >&2; exit 1; }
  echo "Desplegando fogcv-bootstrap..."
  "$AWS_CLI" cloudformation deploy "${AWS_ARGS[@]}" \
    --template-file infra/bootstrap.yaml \
    --stack-name fogcv-bootstrap \
    --capabilities CAPABILITY_NAMED_IAM \
    --parameter-overrides "${PARAMETROS[@]}" "CorreoPresupuesto=$CORREO" \
    --tags proyecto=fogcv env=compartido \
    --no-fail-on-empty-changeset
  STACK=fogcv-bootstrap
else
  if [ -z "$CORREO" ]; then
    echo "Aviso: CORREO_ALERTAS esta vacio, el stack queda sin suscripcion de correo a las alertas." >&2
  fi
  BUCKET="$("$AWS_CLI" cloudformation describe-stacks "${AWS_ARGS[@]}" --stack-name fogcv-bootstrap \
    --query "Stacks[0].Outputs[?OutputKey=='ArtefactosBucket'].OutputValue" --output text)"
  [ -n "$BUCKET" ] && [ "$BUCKET" != None ] || { echo "No se encontro el bucket de artefactos de fogcv-bootstrap" >&2; exit 1; }

  STACK="fogcv-$AMBIENTE"
  mkdir -p infra/.build
  echo "Empaquetando infra/template.yaml..."
  "$AWS_CLI" cloudformation package "${AWS_ARGS[@]}" \
    --template-file infra/template.yaml \
    --s3-bucket "$BUCKET" --s3-prefix "$AMBIENTE" \
    --output-template-file "infra/.build/template-$AMBIENTE.yaml" >/dev/null
  echo "Desplegando $STACK..."
  "$AWS_CLI" cloudformation deploy "${AWS_ARGS[@]}" \
    --template-file "infra/.build/template-$AMBIENTE.yaml" \
    --stack-name "$STACK" \
    --s3-bucket "$BUCKET" --s3-prefix "$AMBIENTE" \
    --capabilities CAPABILITY_IAM CAPABILITY_NAMED_IAM \
    --parameter-overrides "${PARAMETROS[@]}" "CorreoAlertas=$CORREO" \
    --tags proyecto=fogcv "env=$AMBIENTE" \
    --no-fail-on-empty-changeset

  # El panel lee las salidas del stack recien desplegado (URL de la API, key lectura, bucket).
  bash infra/publicar-panel.sh "$AMBIENTE"
fi

# En el CI no se imprimen las salidas: los logs de un repo publico son publicos.
if [ -z "${CI:-}" ]; then
  "$AWS_CLI" cloudformation describe-stacks "${AWS_ARGS[@]}" --stack-name "$STACK" \
    --query "Stacks[0].Outputs[].[OutputKey,OutputValue]" --output table
fi
echo "Listo: $STACK"
