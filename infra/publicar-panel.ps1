# Publica el panel web (Fase 8) en el bucket `panel` del stack (misma logica que publicar-panel.sh).
#
#   infra\publicar-panel.ps1 dev             arma infra\.build\panel-dev\ y lo sube
#   infra\publicar-panel.ps1 prod
#   infra\publicar-panel.ps1 dev -DryRun     muestra que subiria y que borraria, sin tocar el bucket
#
# infra\desplegar.ps1 lo llama al final de dev y prod. Ver publicar-panel.sh para el contenido.
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('dev', 'prod')]
    [string]$Ambiente,
    [switch]$DryRun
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

$stack = "fogcv-$Ambiente"
$salidas = Invoke-Aws cloudformation describe-stacks --stack-name $stack `
    --query "[Stacks[0].Outputs[?OutputKey=='PanelBucket'].OutputValue | [0], Stacks[0].Outputs[?OutputKey=='ApiUrl'].OutputValue | [0], Stacks[0].Outputs[?OutputKey=='ApiKeyLecturaId'].OutputValue | [0]]" `
    --output text
$bucket, $apiUrl, $keyId = "$salidas".Trim() -split '\s+'
foreach ($valor in @($bucket, $apiUrl, $keyId)) {
    if (-not $valor -or $valor -eq 'None') {
        throw "El stack $stack no tiene las salidas PanelBucket, ApiUrl y ApiKeyLecturaId"
    }
}

$key = "$(Invoke-Aws apigateway get-api-key --api-key $keyId --include-value --query value --output text)".Trim()
# Se validan antes de escribirlos dentro de un archivo .js.
if ($key -notmatch '^[A-Za-z0-9]{20,128}$') { throw 'La key lectura no tiene el formato esperado' }
if ($apiUrl -notmatch '^https://[A-Za-z0-9.-]+/[A-Za-z0-9_-]+$') { throw 'ApiUrl no tiene el formato esperado' }

# Ruta absoluta: los metodos de .NET no siguen a Set-Location.
$carpeta = Join-Path (Get-Location).Path "infra\.build\panel-$Ambiente"
Write-Host "Armando infra\.build\panel-$Ambiente..."
if (Test-Path $carpeta) { Remove-Item -Recurse -Force $carpeta }
New-Item -ItemType Directory -Force (Join-Path $carpeta 'resultados') | Out-Null
# Solo lo que es del sitio: ni el README ni el config.js local.
Copy-Item panel\index.html $carpeta
Copy-Item panel\css, panel\js -Destination $carpeta -Recurse
Copy-Item cloud_aws\reglas.json (Join-Path $carpeta 'reglas.json')

$utf8 = New-Object System.Text.UTF8Encoding $false
$config = "// Generado por infra/publicar-panel: no se edita ni va al repo.`n" +
"window.FOGCV = { ambiente: `"$Ambiente`", apiUrl: `"$apiUrl`", apiKey: `"$key`" };`n"
[System.IO.File]::WriteAllText((Join-Path $carpeta 'config.js'), $config, $utf8)

$archivos = @()
if (Test-Path experiments\resultados) {
    $csvs = Get-ChildItem experiments\resultados -File | Where-Object { $_.Extension -eq '.csv' }
    foreach ($csv in $csvs) {
        if ($csv.Name -notmatch '^[A-Za-z0-9._-]+$') {
            Write-Warning "Se omite $($csv.Name) (el nombre solo puede tener letras, numeros, punto, guion y guion bajo)"
            continue
        }
        Copy-Item $csv.FullName (Join-Path $carpeta 'resultados')
        $archivos += '"' + $csv.Name + '"'
    }
}
$generado = (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ')
$indice = "{`"generado`": `"$generado`", `"archivos`": [$($archivos -join ',')]}`n"
[System.IO.File]::WriteAllText((Join-Path $carpeta 'resultados\indice.json'), $indice, $utf8)
Write-Host "Resultados de experimentos: $($archivos.Count) CSV"

# Tipo de cada archivo explicito: en Windows la CLI puede mandar los .js como text/plain, y el
# navegador no carga un modulo de JS con ese tipo. no-cache: el navegador pregunta siempre si cambio.
# @(...) por fuera: un if devuelve texto suelto, y al expandirlo con @ se pasaria letra por letra.
$salida = @(if ($DryRun) { '--dryrun' } else { '--only-show-errors' })
$tipos = [ordered]@{
    html = 'text/html; charset=utf-8'
    js   = 'text/javascript; charset=utf-8'
    css  = 'text/css; charset=utf-8'
    json = 'application/json; charset=utf-8'
    csv  = 'text/csv; charset=utf-8'
}
Write-Host 'Subiendo el panel...'
foreach ($extension in $tipos.Keys) {
    Invoke-Aws s3 cp $carpeta "s3://$bucket/" @salida --recursive `
        --exclude '*' --include "*.$extension" --content-type $tipos[$extension] --cache-control no-cache
}
# Borra lo que ya no existe (y sube cualquier otro tipo de archivo).
Invoke-Aws s3 sync $carpeta "s3://$bucket/" @salida --delete --size-only --cache-control no-cache

Invoke-Aws cloudformation describe-stacks --stack-name $stack `
    --query "Stacks[0].Outputs[?OutputKey=='PanelUrl'].OutputValue" --output text
Write-Host "Listo: panel de $stack"
