#!/usr/bin/env bash
# Construye la imagen de la Lambda inferir_nube (Fase 6) y la sube al ECR del bootstrap.
#
#   bash infra/subir-imagen.sh
#
# La etiqueta es el commit actual (git rev-parse --short HEAD). Al terminar imprime la linea que va en
# infra/parametros/dev.json ("EtiquetaInferirNube=<etiqueta>"). Despues: abrir el PR; al fusionarse,
# el despliegue automatico de dev usa esa etiqueta (ver infra/README.md).
#
# Necesita: Docker, git y la AWS CLI v2 con el perfil fogcv. Funciona en AWS CloudShell.
set -euo pipefail

cd "$(dirname "$0")/.."
REGION="${AWS_REGION:-us-east-1}"

AWS_CLI="${AWS_CLI:-$(command -v aws.exe || command -v aws || true)}"
[ -n "$AWS_CLI" ] || { echo "No se encontro la AWS CLI v2" >&2; exit 1; }
command -v docker >/dev/null || { echo "No se encontro docker" >&2; exit 1; }
AWS_ARGS=(--region "$REGION")
if [ -z "${AWS_ACCESS_KEY_ID:-}" ]; then
  AWS_ARGS+=(--profile "${AWS_PROFILE:-fogcv}")
fi

CARPETA=cloud_aws/inferir_nube
# La etiqueta dice de que commit salio la imagen: con cambios sin commitear no seria cierto.
if [ -n "$(git status --porcelain -- "$CARPETA")" ]; then
  echo "Hay cambios sin commitear en $CARPETA: haz commit antes de subir la imagen." >&2
  exit 1
fi
ETIQUETA="$(git rev-parse --short HEAD)"

REPO="$("$AWS_CLI" cloudformation describe-stacks "${AWS_ARGS[@]}" --stack-name fogcv-bootstrap \
  --query "Stacks[0].Outputs[?OutputKey=='InferirNubeRepositorioUri'].OutputValue" --output text)"
[ -n "$REPO" ] && [ "$REPO" != None ] || { echo "No se encontro la salida InferirNubeRepositorioUri de fogcv-bootstrap" >&2; exit 1; }
IMAGEN="$REPO:$ETIQUETA"

if "$AWS_CLI" ecr describe-images "${AWS_ARGS[@]}" --repository-name fogcv-inferir-nube \
  --image-ids "imageTag=$ETIQUETA" >/dev/null 2>&1; then
  echo "La imagen $ETIQUETA ya esta en ECR: no se vuelve a subir."
else
  echo "Construyendo $IMAGEN..."
  # Lambda no acepta los manifiestos con atestaciones que agrega buildx: --provenance=false.
  if docker buildx version >/dev/null 2>&1; then
    docker buildx build --platform linux/amd64 --provenance=false --load -t "$IMAGEN" "$CARPETA"
  else
    docker build -t "$IMAGEN" "$CARPETA"
  fi

  echo "Subiendo a ECR..."
  "$AWS_CLI" ecr get-login-password "${AWS_ARGS[@]}" | docker login --username AWS --password-stdin "${REPO%%/*}"
  docker push "$IMAGEN"
fi

echo
echo "Listo. En infra/parametros/dev.json va:"
echo "  \"EtiquetaInferirNube=$ETIQUETA\""
