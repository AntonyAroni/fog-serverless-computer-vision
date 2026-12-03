#!/usr/bin/env bash
# Borra un stack de fogcv, vaciando antes sus buckets (CloudFormation no borra buckets con objetos).
#
#   infra/destruir.sh dev|prod|bootstrap [--si]
#
# Pide escribir el nombre del stack para confirmar, salvo con --si.
# En prod las tablas tienen proteccion contra borrado: el borrado falla a proposito.
set -euo pipefail

AMBIENTE="${1:-}"
case "$AMBIENTE" in
  bootstrap | dev | prod) ;;
  *) echo "Uso: $0 dev|prod|bootstrap [--si]" >&2; exit 1 ;;
esac
STACK="fogcv-$AMBIENTE"

REGION="${AWS_REGION:-us-east-1}"
AWS_CLI="${AWS_CLI:-$(command -v aws.exe || command -v aws || true)}"
[ -n "$AWS_CLI" ] || { echo "No se encontro la AWS CLI v2" >&2; exit 1; }
AWS_ARGS=(--region "$REGION")
if [ -z "${AWS_ACCESS_KEY_ID:-}" ]; then
  AWS_ARGS+=(--profile "${AWS_PROFILE:-fogcv}")
fi

if ! "$AWS_CLI" cloudformation describe-stacks "${AWS_ARGS[@]}" --stack-name "$STACK" >/dev/null 2>&1; then
  echo "El stack $STACK no existe: no hay nada que borrar."
  exit 0
fi

if [ "${2:-}" != "--si" ]; then
  read -r -p "Se borrara $STACK con todos sus datos. Escribe $STACK para confirmar: " respuesta
  [ "$respuesta" = "$STACK" ] || { echo "Cancelado."; exit 1; }
fi

case "$AMBIENTE" in
  bootstrap) SALIDAS_BUCKET="'ArtefactosBucket'" ;;
  *) SALIDAS_BUCKET="'SnapshotsBucket','PanelBucket'" ;;
esac
BUCKETS="$("$AWS_CLI" cloudformation describe-stacks "${AWS_ARGS[@]}" --stack-name "$STACK" \
  --query "Stacks[0].Outputs[?contains([$SALIDAS_BUCKET], OutputKey)].OutputValue" --output text)"
for bucket in $BUCKETS; do
  if "$AWS_CLI" s3api head-bucket "${AWS_ARGS[@]}" --bucket "$bucket" >/dev/null 2>&1; then
    echo "Vaciando el bucket $bucket..."
    "$AWS_CLI" s3 rm "${AWS_ARGS[@]}" "s3://$bucket" --recursive --only-show-errors
  fi
done

echo "Borrando $STACK (tarda unos minutos)..."
"$AWS_CLI" cloudformation delete-stack "${AWS_ARGS[@]}" --stack-name "$STACK"
if ! "$AWS_CLI" cloudformation wait stack-delete-complete "${AWS_ARGS[@]}" --stack-name "$STACK"; then
  echo "El borrado fallo. Motivo:" >&2
  "$AWS_CLI" cloudformation describe-stack-events "${AWS_ARGS[@]}" --stack-name "$STACK" \
    --query "StackEvents[?ResourceStatus=='DELETE_FAILED'].[LogicalResourceId,ResourceStatusReason]" --output text >&2
  exit 1
fi
echo "Listo: $STACK borrado."
