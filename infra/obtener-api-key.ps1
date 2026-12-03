# Imprime el valor de una API key del stack, para copiarlo al .env (nunca al repo).
#
#   infra\obtener-api-key.ps1 dev fog        key de los nodos fog  (AWS_API_KEY del fog)
#   infra\obtener-api-key.ps1 dev lectura    key de la app y el panel
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('dev', 'prod')]
    [string]$Ambiente,
    [Parameter(Mandatory = $true)]
    [ValidateSet('fog', 'lectura')]
    [string]$Tipo
)

$region = if ($env:AWS_REGION) { $env:AWS_REGION } else { 'us-east-1' }
$perfil = if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { 'fogcv' }

# `aws` a secas puede ser la CLI v1: se busca aws.exe, que es la v2.
$aws = (Get-Command aws.exe -ErrorAction SilentlyContinue).Source
if (-not $aws) { $aws = 'C:\Program Files\Amazon\AWSCLIV2\aws.exe' }
if (-not (Test-Path $aws)) { throw 'No se encontro la AWS CLI v2' }
$awsArgs = @('--region', $region)
if (-not $env:AWS_ACCESS_KEY_ID) { $awsArgs += @('--profile', $perfil) }

$salida = if ($Tipo -eq 'fog') { 'ApiKeyFogId' } else { 'ApiKeyLecturaId' }
$id = & $aws cloudformation describe-stacks @awsArgs --stack-name "fogcv-$Ambiente" `
    --query "Stacks[0].Outputs[?OutputKey=='$salida'].OutputValue" --output text
if ($LASTEXITCODE -ne 0 -or -not $id -or $id -eq 'None') {
    throw "El stack fogcv-$Ambiente no tiene la salida $salida (falta desplegar la Fase 2?)"
}

& $aws apigateway get-api-key @awsArgs --api-key $id --include-value --query value --output text
if ($LASTEXITCODE -ne 0) { throw 'No se pudo leer la API key' }
