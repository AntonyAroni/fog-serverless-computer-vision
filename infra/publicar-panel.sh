#!/usr/bin/env bash
# Publica el panel web (Fase 8) en el bucket `panel` del stack.
#
#   infra/publicar-panel.sh dev             arma infra/.build/panel-dev/ y lo sube
#   infra/publicar-panel.sh prod
#   infra/publicar-panel.sh dev --dryrun    muestra que subiria y que borraria, sin tocar el bucket
#
# infra/desplegar lo llama al final de dev y prod. La carpeta que se sube lleva:
#   - index.html, css/ y js/ de panel/;
#   - config.js con la URL de la API y la key `lectura` (se genera aqui; nunca va al repo);
#   - reglas.json, copiado de cloud_aws/;
#   - resultados/: los CSV de experiments/resultados/ y su indice.json (Fase 9).
set -euo pipefail

AMBIENTE="${1:-}"
case "$AMBIENTE" in
  dev | prod) ;;
  *) echo "Uso: $0 dev|prod [--dryrun]" >&2; exit 1 ;;
esac
# Sin --dryrun no se lista cada archivo: los logs del CI son publicos.
SALIDA=(--only-show-errors)
[ "${2:-}" = --dryrun ] && SALIDA=(--dryrun)

cd "$(dirname "$0")/.."
REGION="${AWS_REGION:-us-east-1}"

# En Windows (Git Bash), `aws` puede ser la CLI v1: se prefiere aws.exe, que es la v2.
AWS_CLI="${AWS_CLI:-$(command -v aws.exe || command -v aws || true)}"
[ -n "$AWS_CLI" ] || { echo "No se encontro la AWS CLI v2" >&2; exit 1; }

AWS_ARGS=(--region "$REGION")
if [ -z "${AWS_ACCESS_KEY_ID:-}" ]; then
  AWS_ARGS+=(--profile "${AWS_PROFILE:-fogcv}")
fi

STACK="fogcv-$AMBIENTE"
# Una sola consulta para las tres salidas. aws.exe termina las lineas con \r\n.
read -r BUCKET API_URL KEY_ID < <("$AWS_CLI" cloudformation describe-stacks "${AWS_ARGS[@]}" --stack-name "$STACK" \
  --query "[Stacks[0].Outputs[?OutputKey=='PanelBucket'].OutputValue | [0], Stacks[0].Outputs[?OutputKey=='ApiUrl'].OutputValue | [0], Stacks[0].Outputs[?OutputKey=='ApiKeyLecturaId'].OutputValue | [0]]" \
  --output text | tr -d '\r')
for valor in "$BUCKET" "$API_URL" "$KEY_ID"; do
  [ -n "$valor" ] && [ "$valor" != None ] || { echo "El stack $STACK no tiene las salidas PanelBucket, ApiUrl y ApiKeyLecturaId" >&2; exit 1; }
done

KEY="$("$AWS_CLI" apigateway get-api-key "${AWS_ARGS[@]}" --api-key "$KEY_ID" --include-value \
  --query value --output text | tr -d '\r')"
# Se validan antes de escribirlos dentro de un archivo .js.
[[ "$KEY" =~ ^[A-Za-z0-9]{20,128}$ ]] || { echo "La key lectura no tiene el formato esperado" >&2; exit 1; }
[[ "$API_URL" =~ ^https://[A-Za-z0-9.-]+/[A-Za-z0-9_-]+$ ]] || { echo "ApiUrl no tiene el formato esperado" >&2; exit 1; }
# En GitHub Actions, por si algun paso llegara a imprimirla.
[ -n "${GITHUB_ACTIONS:-}" ] && echo "::add-mask::$KEY"

CARPETA="infra/.build/panel-$AMBIENTE"
echo "Armando $CARPETA..."
rm -rf "$CARPETA"
mkdir -p "$CARPETA/resultados"
# Solo lo que es del sitio: ni el README ni el config.js local.
cp panel/index.html "$CARPETA/"
cp -R panel/css panel/js "$CARPETA/"
cp cloud_aws/reglas.json "$CARPETA/reglas.json"
cat > "$CARPETA/config.js" <<EOF
// Generado por infra/publicar-panel: no se edita ni va al repo.
window.FOGCV = { ambiente: "$AMBIENTE", apiUrl: "$API_URL", apiKey: "$KEY" };
EOF

ARCHIVOS=()
for csv in experiments/resultados/*.csv; do
  [ -e "$csv" ] || continue
  nombre="$(basename "$csv")"
  if [[ ! "$nombre" =~ ^[A-Za-z0-9._-]+$ ]]; then
    echo "Aviso: se omite $nombre (el nombre solo puede tener letras, numeros, punto, guion y guion bajo)" >&2
    continue
  fi
  cp "$csv" "$CARPETA/resultados/"
  ARCHIVOS+=("\"$nombre\"")
done
LISTA="$(IFS=,; echo "${ARCHIVOS[*]:-}")"
printf '{"generado": "%s", "archivos": [%s]}\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$LISTA" > "$CARPETA/resultados/indice.json"
echo "Resultados de experimentos: ${#ARCHIVOS[@]} CSV"

# Tipo de cada archivo explicito: en Windows la CLI puede mandar los .js como text/plain, y el
# navegador no carga un modulo de JS con ese tipo. no-cache: el navegador pregunta siempre si cambio.
echo "Subiendo el panel..."
subir() {
  "$AWS_CLI" s3 cp "$CARPETA" "s3://$BUCKET/" "${AWS_ARGS[@]}" "${SALIDA[@]}" --recursive \
    --exclude "*" --include "*.$1" --content-type "$2" --cache-control no-cache
}
subir html "text/html; charset=utf-8"
subir js "text/javascript; charset=utf-8"
subir css "text/css; charset=utf-8"
subir json "application/json; charset=utf-8"
subir csv "text/csv; charset=utf-8"
# Borra lo que ya no existe (y sube cualquier otro tipo de archivo).
"$AWS_CLI" s3 sync "$CARPETA" "s3://$BUCKET/" "${AWS_ARGS[@]}" "${SALIDA[@]}" --delete --size-only \
  --cache-control no-cache

if [ -z "${CI:-}" ]; then
  "$AWS_CLI" cloudformation describe-stacks "${AWS_ARGS[@]}" --stack-name "$STACK" \
    --query "Stacks[0].Outputs[?OutputKey=='PanelUrl'].OutputValue" --output text
fi
echo "Listo: panel de $STACK"
