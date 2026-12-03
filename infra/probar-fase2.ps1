# Verificacion de la Fase 2 ("Hecho cuando" del plan) contra un stack ya desplegado.
#
#   infra\probar-fase2.ps1 dev
#
# Manda eventos a POST /events y revisa: 202 con la key fog, 403 sin key, 400 con JSON invalido,
# 429 con la key lectura, que los eventos lleguen a la tabla y que la DLQ quede vacia.
# El correo de la alerta hay que revisarlo a mano.
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('dev', 'prod')]
    [string]$Ambiente
)

$ErrorActionPreference = 'Stop'
# PowerShell 5.1 usa TLS 1.0 por defecto y API Gateway exige TLS 1.2.
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$region = if ($env:AWS_REGION) { $env:AWS_REGION } else { 'us-east-1' }
$perfil = if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { 'fogcv' }
$aws = (Get-Command aws.exe -ErrorAction SilentlyContinue).Source
if (-not $aws) { $aws = 'C:\Program Files\Amazon\AWSCLIV2\aws.exe' }
$awsArgs = @('--region', $region)
if (-not $env:AWS_ACCESS_KEY_ID) { $awsArgs += @('--profile', $perfil) }

function Salida([string]$clave) {
    $v = & $aws cloudformation describe-stacks @awsArgs --stack-name "fogcv-$Ambiente" `
        --query "Stacks[0].Outputs[?OutputKey=='$clave'].OutputValue" --output text
    if (-not $v -or $v -eq 'None') { throw "Falta la salida $clave en fogcv-$Ambiente" }
    return $v
}

function Enviar([string]$cuerpo, [string]$key) {
    $headers = @{ 'Content-Type' = 'application/json' }
    if ($key) { $headers['x-api-key'] = $key }
    try {
        $r = Invoke-WebRequest -Uri $url -Method Post -Body $cuerpo -Headers $headers -UseBasicParsing
        return [int]$r.StatusCode
    }
    catch {
        if ($_.Exception.Response) { return [int]$_.Exception.Response.StatusCode }
        throw
    }
}

$resultados = @()
function Verificar([string]$nombre, $esperado, $obtenido) {
    $ok = "$esperado" -eq "$obtenido"
    $script:resultados += [pscustomobject]@{ Prueba = $nombre; Esperado = $esperado; Obtenido = $obtenido; OK = $ok }
}

$url = Salida 'ApiEventosUrl'
$tabla = Salida 'EventosTabla'
$dlq = Salida 'EventosDlqUrl'
$keyFog = & (Join-Path $PSScriptRoot 'obtener-api-key.ps1') $Ambiente fog
$keyLectura = & (Join-Path $PSScriptRoot 'obtener-api-key.ps1') $Ambiente lectura

$ahora = (Get-Date).ToUniversalTime()
$tsNormal = $ahora.ToString("yyyy-MM-dd'T'HH:mm:ss.fff'Z'")
# 04:00 UTC = 23:00 en Peru: cae en la regla persona-de-noche de cloud_aws/reglas.json.
$tsNoche = $ahora.ToString("yyyy-MM-dd") + 'T04:00:00.000Z'
$device = 'prueba-fase2'

function Evento([string]$ts) {
    return (@{
            device_id   = $device; fog_node_id = 'fog-prueba'; timestamp = $ts
            event_type  = 'new_detection'; label = 'person'; confidence = 0.9; count = 1
        } | ConvertTo-Json -Compress)
}

Verificar 'evento valido con key fog' 202 (Enviar (Evento $tsNormal) $keyFog)
Verificar 'evento de noche (alerta)' 202 (Enviar (Evento $tsNoche) $keyFog)
Verificar 'sin API key' 403 (Enviar (Evento $tsNormal) '')
Verificar 'JSON invalido' 400 (Enviar '{"device_id": "x"}' $keyFog)
Verificar 'escritura con key lectura' 429 (Enviar (Evento $tsNormal) $keyLectura)

Write-Host 'Esperando 15 s a que procesar_eventos lea la cola...'
Start-Sleep -Seconds 15

foreach ($par in @(@('evento guardado en la tabla', $tsNormal, ''), @('alerta marcada en la tabla', $tsNoche, '1'))) {
    $clave = (@{ device_id = @{ S = $device }; timestamp = @{ S = $par[1] } } | ConvertTo-Json -Compress).Replace('"', '\"')
    $item = & $aws dynamodb get-item @awsArgs --table-name $tabla --key $clave --output json | ConvertFrom-Json
    if ($par[2]) {
        Verificar $par[0] $par[2] $item.Item.alert.S
    }
    else {
        Verificar $par[0] $device $item.Item.device_id.S
    }
}

$enDlq = & $aws sqs get-queue-attributes @awsArgs --queue-url $dlq `
    --attribute-names ApproximateNumberOfMessages --query 'Attributes.ApproximateNumberOfMessages' --output text
Verificar 'DLQ vacia' 0 $enDlq

$resultados | Format-Table -AutoSize
Write-Host 'Revisa tambien el correo de alertas: debe llegar "fogcv alerta: persona-de-noche".'
if ($resultados | Where-Object { -not $_.OK }) { exit 1 }
