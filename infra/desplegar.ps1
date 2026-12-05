# Crea o actualiza un stack de fogcv (misma logica que desplegar.sh).
#
#   infra\desplegar.ps1 bootstrap   stack fogcv-bootstrap (una sola vez, con credenciales de administrador)
#   infra\desplegar.ps1 dev         stack fogcv-dev   (empaqueta y despliega infra/template.yaml, y publica el panel)
#   infra\desplegar.ps1 prod        stack fogcv-prod
#
# Parametros: infra\parametros\<ambiente>.json + CORREO_ALERTAS (variable de entorno o .env).
# Credenciales: el perfil fogcv (o AWS_PROFILE).
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('bootstrap', 'dev', 'prod')]
    [string]$Ambiente
)

function Invoke-Aws {
    & $script:Aws @args @script:AwsArgs
    if ($LASTEXITCODE -ne 0) { throw "Fallo: aws $($args -join ' ')" }
}

Set-Location (Split-Path -Parent $PSScriptRoot)
$region = if ($env:AWS_REGION) { $env:AWS_REGION } else { 'us-east-1' }
$perfil = if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { 'fogcv' }

# `aws` a secas puede ser la CLI v1: se busca aws.exe, que es la v2.
$script:Aws = (Get-Command aws.exe -ErrorAction SilentlyContinue).Source
if (-not $script:Aws) { $script:Aws = 'C:\Program Files\Amazon\AWSCLIV2\aws.exe' }
if (-not (Test-Path $script:Aws)) { throw 'No se encontro la AWS CLI v2' }
$script:AwsArgs = @('--region', $region)
if (-not $env:AWS_ACCESS_KEY_ID) { $script:AwsArgs += @('--profile', $perfil) }

# El correo no va en el repo: viene del entorno o del .env.
$correo = $env:CORREO_ALERTAS
if (-not $correo -and (Test-Path .env)) {
    $linea = Get-Content .env | Where-Object { $_ -match '^CORREO_ALERTAS=' } | Select-Object -Last 1
    if ($linea) { $correo = ($linea -replace '^CORREO_ALERTAS=', '').Trim('"', ' ') }
}

# infra\parametros\<ambiente>.json es una lista de "Clave=Valor".
$parametros = [string[]](Get-Content "infra\parametros\$Ambiente.json" -Raw | ConvertFrom-Json)

if ($Ambiente -eq 'bootstrap') {
    if (-not $correo) { throw 'Falta CORREO_ALERTAS (en el .env): el presupuesto lo necesita' }
    $stack = 'fogcv-bootstrap'
    Write-Host "Desplegando $stack..."
    Invoke-Aws cloudformation deploy `
        --template-file infra/bootstrap.yaml `
        --stack-name $stack `
        --capabilities CAPABILITY_NAMED_IAM `
        --parameter-overrides @parametros "CorreoPresupuesto=$correo" `
        --tags proyecto=fogcv env=compartido `
        --no-fail-on-empty-changeset
}
else {
    if (-not $correo) {
        Write-Warning 'CORREO_ALERTAS esta vacio: el stack queda sin suscripcion de correo a las alertas.'
    }
    $bucket = Invoke-Aws cloudformation describe-stacks --stack-name fogcv-bootstrap `
        --query "Stacks[0].Outputs[?OutputKey=='ArtefactosBucket'].OutputValue" --output text
    if (-not $bucket -or $bucket -eq 'None') { throw 'No se encontro el bucket de artefactos de fogcv-bootstrap' }

    $stack = "fogcv-$Ambiente"
    New-Item -ItemType Directory -Force infra\.build | Out-Null
    Write-Host 'Empaquetando infra/template.yaml...'
    Invoke-Aws cloudformation package `
        --template-file infra/template.yaml `
        --s3-bucket $bucket --s3-prefix $Ambiente `
        --output-template-file "infra/.build/template-$Ambiente.yaml" | Out-Null
    Write-Host "Desplegando $stack..."
    Invoke-Aws cloudformation deploy `
        --template-file "infra/.build/template-$Ambiente.yaml" `
        --stack-name $stack `
        --s3-bucket $bucket --s3-prefix $Ambiente `
        --capabilities CAPABILITY_IAM CAPABILITY_NAMED_IAM `
        --parameter-overrides @parametros "CorreoAlertas=$correo" `
        --tags proyecto=fogcv "env=$Ambiente" `
        --no-fail-on-empty-changeset

    # El panel lee las salidas del stack recien desplegado (URL de la API, key lectura, bucket).
    & (Join-Path $PSScriptRoot 'publicar-panel.ps1') $Ambiente
}

Invoke-Aws cloudformation describe-stacks --stack-name $stack `
    --query 'Stacks[0].Outputs[].[OutputKey,OutputValue]' --output table
Write-Host "Listo: $stack"
