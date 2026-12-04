#!/usr/bin/env bash
# Verificacion de la Fase 6 ("Hecho cuando" del plan) contra un stack ya desplegado.
#
#   bash infra/probar-fase6.sh dev [imagen.jpg]
#
# Manda bus.jpg (o la imagen que le pases) a POST /infer y comprueba que devuelve las mismas clases que
# el fog: 4 person y 1 bus para bus.jpg. Revisa tambien 403 sin key, 400 con un cuerpo que no es un JPEG
# y que la key lectura puede usarla. Al final mide el tiempo de respuesta en caliente (10 peticiones) y
# muestra los arranques en frio que registro CloudWatch ("Init Duration").
#
# Necesita: AWS CLI v2 con el perfil fogcv, curl y python3.
set -uo pipefail

AMBIENTE="${1:-}"
case "$AMBIENTE" in dev | prod) ;; *) echo "Uso: $0 dev|prod [imagen.jpg]" >&2; exit 1 ;; esac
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
  [ -n "$v" ] && [ "$v" != None ] || { echo "Falta la salida $1 en fogcv-$AMBIENTE (EtiquetaInferirNube vacia?)" >&2; exit 1; }
  echo "$v"
}

json_campo() { python3 -c "import json,sys; d=json.loads(sys.argv[1]); print($2)" "$1" 2>/dev/null; }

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

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

IMAGEN="${2:-}"
if [ -z "$IMAGEN" ]; then
  IMAGEN="$TMP/bus.jpg"
  curl -sfL -o "$IMAGEN" https://github.com/ultralytics/assets/releases/download/v0.0.0/bus.jpg \
    || { echo "No se pudo descargar bus.jpg: pasa una imagen como segundo argumento" >&2; exit 1; }
  ESPERADO='{"bus": 1, "person": 4}'
fi

URL="$(salida ApiInferirUrl)"
FUNCION="$(salida InferirNubeFuncion)"
KEY_FOG="$(bash infra/obtener-api-key.sh "$AMBIENTE" fog)"
KEY_LECTURA="$(bash infra/obtener-api-key.sh "$AMBIENTE" lectura)"

# inferir KEY ARCHIVO [CONTENT-TYPE]: guarda el cuerpo en $TMP/r.json e imprime "codigo segundos"
inferir() {
  local args=(-s -o "$TMP/r.json" -w '%{http_code} %{time_total}' -X POST "$URL?device_id=prueba-fase6"
    -H "Content-Type: ${3:-image/jpeg}" --data-binary "@$2")
  [ -n "$1" ] && args+=(-H "x-api-key: $1")
  curl "${args[@]}"
}

echo "POST /infer"
read -r COD SEG < <(inferir "$KEY_FOG" "$IMAGEN")
PRIMERA="$(cat "$TMP/r.json")"
verificar 'con la key fog' 200 "$COD"
FRIO="$(json_campo "$PRIMERA" "d.get('arranque_en_frio')")"
echo "         primera peticion: ${SEG}s, arranque_en_frio=$FRIO, carga del modelo $(json_campo "$PRIMERA" "d.get('carga_modelo_ms')") ms"
CONTEOS="$(json_campo "$PRIMERA" "json.dumps(dict(sorted(d['counts'].items())))")"
if [ -n "${ESPERADO:-}" ]; then
  verificar 'mismas clases que el fog (bus.jpg)' "$ESPERADO" "$CONTEOS"
else
  echo "         clases: $CONTEOS"
fi
verificar 'responde el tamano de la imagen' si "$(json_campo "$PRIMERA" "'si' if d['frame_width']>0 and d['frame_height']>0 else 'no'")"
verificar 'cada deteccion con label, confidence y bbox' si \
  "$(json_campo "$PRIMERA" "'si' if all(set(x)=={'label','confidence','bbox'} and len(x['bbox'])==4 for x in d['detections']) else 'no'")"

read -r COD _ < <(inferir "$KEY_LECTURA" "$IMAGEN")
verificar 'con la key lectura' 200 "$COD"
read -r COD _ < <(inferir "" "$IMAGEN")
verificar 'sin key' 403 "$COD"
printf 'no soy un jpeg' >"$TMP/texto.jpg"
read -r COD _ < <(inferir "$KEY_FOG" "$TMP/texto.jpg")
verificar 'cuerpo que no es una imagen' 400 "$COD"
printf '{"frame": "x"}' >"$TMP/cuerpo.json"
read -r COD _ < <(inferir "$KEY_FOG" "$TMP/cuerpo.json" application/json)
verificar 'Content-Type application/json' 400 "$COD"

echo "Tiempo en caliente (10 peticiones con la key fog)"
: >"$TMP/tiempos.txt"
for _ in $(seq 10); do
  read -r COD SEG < <(inferir "$KEY_FOG" "$IMAGEN")
  echo "$COD $SEG $(json_campo "$(cat "$TMP/r.json")" "d.get('latency_ms')")" >>"$TMP/tiempos.txt"
done
python3 - "$TMP/tiempos.txt" <<'EOF'
import statistics, sys
filas = [l.split() for l in open(sys.argv[1]) if l.strip()]
ok = [f for f in filas if f[0] == "200"]
if not ok:
    print("  ninguna respuesta 200")
    sys.exit()
total = [float(f[1]) * 1000 for f in ok]
inferencia = [float(f[2]) for f in ok if f[2] != "None"]
print(f"  {len(ok)}/{len(filas)} con 200")
print(f"  respuesta completa (desde aqui): mediana {statistics.median(total):.0f} ms, "
      f"min {min(total):.0f}, max {max(total):.0f}")
print(f"  inferencia en la Lambda (latency_ms): mediana {statistics.median(inferencia):.1f} ms")
EOF

echo "Arranques en frio registrados (CloudWatch, ultima hora)"
DESDE=$(( ($(date +%s) - 3600) * 1000 ))
"$AWS_CLI" logs filter-log-events "${AWS_ARGS[@]}" --log-group-name "/aws/lambda/$FUNCION" \
  --start-time "$DESDE" --filter-pattern '"Init Duration"' --output json >"$TMP/logs.json" 2>/dev/null \
  || echo '{"events": []}' >"$TMP/logs.json"
python3 - "$TMP/logs.json" <<'EOF'
import json, re, sys
eventos = json.load(open(sys.argv[1])).get("events", [])
if not eventos:
    print("  ninguno en la ultima hora")
for e in eventos:
    m = e["message"]
    def campo(patron):
        r = re.search(patron + r": ([0-9.]+)", m)
        return r.group(1) if r else "?"
    inicio, peticion, memoria = campo("Init Duration"), campo(r"\tDuration"), campo("Max Memory Used")
    print(f"  inicio {inicio} ms + peticion {peticion} ms, memoria usada {memoria} MB")
EOF

echo
echo "$((TOTAL - FALLOS)) de $TOTAL en verde"
[ "$FALLOS" -eq 0 ]
