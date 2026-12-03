#!/usr/bin/env bash
# Imprime el valor de una API key del stack, para copiarlo al .env (nunca al repo).
#
#   bash infra/obtener-api-key.sh dev fog        key de los nodos fog  (AWS_API_KEY del fog)
#   bash infra/obtener-api-key.sh dev lectura    key de la app y el panel
set -euo pipefail

AMBIENTE="${1:-}"
TIPO="${2:-}"
case "$AMBIENTE" in dev | prod) ;; *) echo "Uso: $0 dev|prod fog|lectura" >&2; exit 1 ;; esac
case "$TIPO" in
  fog) SALIDA=ApiKeyFogId ;;
  lectura) SALIDA=ApiKeyLecturaId ;;
  *) echo "Uso: $0 dev|prod fog|lectura" >&2; exit 1 ;;
esac

AWS_CLI="${AWS_CLI:-$(command -v aws.exe || command -v aws || true)}"
[ -n "$AWS_CLI" ] || { echo "No se encontro la AWS CLI v2" >&2; exit 1; }
AWS_ARGS=(--region "${AWS_REGION:-us-east-1}")
if [ -z "${AWS_ACCESS_KEY_ID:-}" ]; then
  AWS_ARGS+=(--profile "${AWS_PROFILE:-fogcv}")
fi

ID="$("$AWS_CLI" cloudformation describe-stacks "${AWS_ARGS[@]}" --stack-name "fogcv-$AMBIENTE" \
  --query "Stacks[0].Outputs[?OutputKey=='$SALIDA'].OutputValue" --output text)"
[ -n "$ID" ] && [ "$ID" != None ] || { echo "El stack fogcv-$AMBIENTE no tiene la salida $SALIDA (falta desplegar la Fase 2?)" >&2; exit 1; }

"$AWS_CLI" apigateway get-api-key "${AWS_ARGS[@]}" --api-key "$ID" --include-value --query value --output text
