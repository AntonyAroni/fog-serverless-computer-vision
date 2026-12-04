#!/usr/bin/env bash
# Verificacion de la Fase 3 ("Hecho cuando" del plan) contra un stack ya desplegado.
#
#   bash infra/probar-fase3.sh dev
#
# Revisa GET /events (orden, filtros, 400 y 403), el OPTIONS de CORS, GET /nodes y POST /snapshots/url
# (429 con la key lectura). Luego sube una foto con la URL de snapshot_url, manda un evento con su
# s3_key y comprueba que GET /events lo devuelve con una foto_url que funciona.
# Al final imprime esa foto_url para abrirla en el navegador (vale 5 minutos).
#
# Necesita: AWS CLI v2 con el perfil fogcv, curl y python3.
set -uo pipefail

AMBIENTE="${1:-}"
case "$AMBIENTE" in dev | prod) ;; *) echo "Uso: $0 dev|prod" >&2; exit 1 ;; esac
cd "$(dirname "$0")/.."

AWS_CLI="${AWS_CLI:-$(command -v aws.exe || command -v aws || true)}"
[ -n "$AWS_CLI" ] || { echo "No se encontro la AWS CLI v2" >&2; exit 1; }
AWS_ARGS=(--region "${AWS_REGION:-us-east-1}")
if [ -z "${AWS_ACCESS_KEY_ID:-}" ]; then
  AWS_ARGS+=(--profile "${AWS_PROFILE:-fogcv}")
fi

salida() {
  local v
  v="$("$AWS_CLI" cloudformation describe-stacks "${AWS_ARGS[@]}" --stack-name "fogcv-$AMBIENTE" \
    --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue" --output text)"
  [ -n "$v" ] && [ "$v" != None ] || { echo "Falta la salida $1 en fogcv-$AMBIENTE" >&2; exit 1; }
  echo "$v"
}

# Lee un campo de un JSON: json_campo '<json>' 'expresion python sobre d'
json_campo() { python3 -c "import json,sys; d=json.loads(sys.argv[1]); print($2)" "$1" 2>/dev/null; }

# codigo METODO URL [KEY] [CUERPO]: imprime solo el codigo HTTP
codigo() {
  local args=(-s -o /dev/null -w '%{http_code}' -X "$1" "$2")
  [ -n "${3:-}" ] && args+=(-H "x-api-key: $3")
  [ -n "${4:-}" ] && args+=(-H 'Content-Type: application/json' -d "$4")
  curl "${args[@]}"
}

TOTAL=0
FALLOS=0
verificar() { # nombre esperado obtenido
  TOTAL=$((TOTAL + 1))
  if [ "$2" = "$3" ]; then
    printf '  OK     %-45s %s\n' "$1" "$3"
  else
    printf '  FALLA  %-45s esperado %s, obtenido %s\n' "$1" "$2" "$3"
    FALLOS=$((FALLOS + 1))
  fi
}

API="$(salida ApiUrl)"
KEY_FOG="$(bash infra/obtener-api-key.sh "$AMBIENTE" fog)"
KEY_LECTURA="$(bash infra/obtener-api-key.sh "$AMBIENTE" lectura)"

echo "GET /events y GET /nodes"
CUERPO="$(curl -s "$API/events?label=person&limit=100" -H "x-api-key: $KEY_LECTURA")"
verificar 'GET /events?label=person' 200 "$(codigo GET "$API/events?label=person" "$KEY_LECTURA")"
verificar 'trae los eventos de prueba de la Fase 2' si \
  "$(json_campo "$CUERPO" "'si' if any(i['device_id']=='prueba-fase2' for i in d['items']) else 'no'")"
verificar 'del mas nuevo al mas viejo' si \
  "$(json_campo "$CUERPO" "'si' if [i['timestamp'] for i in d['items']]==sorted([i['timestamp'] for i in d['items']],reverse=True) else 'no'")"
verificar 'solo label=person' si "$(json_campo "$CUERPO" "'si' if all(i['label']=='person' for i in d['items']) else 'no'")"
verificar 'limit=abc' 400 "$(codigo GET "$API/events?limit=abc" "$KEY_LECTURA")"
verificar 'desde mal escrita' 400 "$(codigo GET "$API/events?desde=ayer" "$KEY_LECTURA")"
verificar 'GET /events sin key' 403 "$(codigo GET "$API/events")"
verificar 'GET /events sin filtros' 200 "$(codigo GET "$API/events" "$KEY_LECTURA")"
verificar 'GET /events?alert=1' 200 "$(codigo GET "$API/events?alert=1" "$KEY_LECTURA")"
verificar 'GET /nodes' 200 "$(codigo GET "$API/nodes" "$KEY_LECTURA")"

echo "CORS"
verificar 'OPTIONS /events sin key' 200 "$(codigo OPTIONS "$API/events")"
verificar 'OPTIONS /nodes sin key' 200 "$(codigo OPTIONS "$API/nodes")"
CORS_403="$(curl -s -D - -o /dev/null "$API/events" | tr -d '\r' | grep -i '^access-control-allow-origin:' | cut -d' ' -f2)"
verificar 'cabecera CORS en el 403' '*' "$CORS_403"

echo "POST /snapshots/url y foto_url"
DEVICE=prueba-fase3
TS="$(date -u +%Y-%m-%dT%H:%M:%S.000Z)"
PETICION="{\"device_id\": \"$DEVICE\", \"timestamp\": \"$TS\"}"
verificar 'POST /snapshots/url con key lectura' 429 "$(codigo POST "$API/snapshots/url" "$KEY_LECTURA" "$PETICION")"
verificar 'POST /snapshots/url invalido' 400 \
  "$(codigo POST "$API/snapshots/url" "$KEY_FOG" '{"device_id": "../x", "timestamp": "ayer"}')"

R="$(curl -s -X POST "$API/snapshots/url" -H "x-api-key: $KEY_FOG" -H 'Content-Type: application/json' -d "$PETICION")"
URL_PUT="$(json_campo "$R" "d['url']")"
S3_KEY="$(json_campo "$R" "d['s3_key']")"
verificar 'POST /snapshots/url devuelve s3_key' "snapshots/$DEVICE/${TS//[:.]/-}.jpg" "$S3_KEY"

# Foto de prueba (JPEG de 160x120). Para usar otra: FOTO=ruta/a/foto.jpg bash infra/probar-fase3.sh dev
FOTO="${FOTO:-}"
if [ -z "$FOTO" ]; then
  FOTO="$(mktemp --suffix=.jpg)"
  base64 -d >"$FOTO" <<'JPEG'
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
JPEG
fi
verificar 'PUT de la foto a S3' 200 \
  "$(curl -s -o /dev/null -w '%{http_code}' -X PUT -H 'Content-Type: image/jpeg' --data-binary @"$FOTO" "$URL_PUT")"

EVENTO="{\"device_id\": \"$DEVICE\", \"fog_node_id\": \"fog-prueba\", \"timestamp\": \"$TS\", \"event_type\": \"new_detection\", \"label\": \"person\", \"confidence\": 0.9, \"count\": 1, \"s3_key\": \"$S3_KEY\"}"
verificar 'POST /events con s3_key' 202 "$(codigo POST "$API/events" "$KEY_FOG" "$EVENTO")"

echo "Esperando 15 s a que procesar_eventos lea la cola..."
sleep 15
R="$(curl -s "$API/events?device_id=$DEVICE&limit=1" -H "x-api-key: $KEY_LECTURA")"
FOTO_URL="$(json_campo "$R" "d['items'][0].get('foto_url','')")"
verificar 'el evento trae foto_url' si "$([ -n "$FOTO_URL" ] && echo si || echo no)"
DESCARGA="$(mktemp)"
verificar 'GET de foto_url' 200 "$(curl -s -o "$DESCARGA" -w '%{http_code}' "$FOTO_URL")"
verificar 'la foto descargada es la que se subio' si "$(cmp -s "$FOTO" "$DESCARGA" && echo si || echo no)"

echo
echo "$((TOTAL - FALLOS)) de $TOTAL pruebas OK."
echo "Abre esta foto_url en el navegador (vale 5 minutos):"
echo "$FOTO_URL"
[ "$FALLOS" -eq 0 ]
