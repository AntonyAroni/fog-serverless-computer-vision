# Construye la imagen de la Lambda inferir_nube (Fase 6) y la sube al ECR del bootstrap
# (misma logica que subir-imagen.sh).
#
#   infra\subir-imagen.ps1
#
# La etiqueta es el commit actual (git rev-parse --short HEAD). Al terminar imprime la linea que va en
# infra\parametros\dev.json ("EtiquetaInferirNube=<etiqueta>").
#
# Necesita: Docker Desktop, git y la AWS CLI v2 con el perfil fogcv.
function Invoke-Aws {
    & $script:Aws @args @script:AwsArgs
    if ($LASTEXITCODE -ne 0) { throw "Fallo: aws $($args -join ' ')" }
}

function Invoke-Docker {
    & docker @args
    if ($LASTEXITCODE -ne 0) { throw "Fallo: docker $($args -join ' ')" }
}

Set-Location (Split-Path -Parent $PSScriptRoot)
$region = if ($env:AWS_REGION) { $env:AWS_REGION } else { 'us-east-1' }
$perfil = if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { 'fogcv' }

# `aws` a secas puede ser la CLI v1: se busca aws.exe, que es la v2.
$script:Aws = (Get-Command aws.exe -ErrorAction SilentlyContinue).Source
if (-not $script:Aws) { $script:Aws = 'C:\Program Files\Amazon\AWSCLIV2\aws.exe' }
if (-not (Test-Path $script:Aws)) { throw 'No se encontro la AWS CLI v2' }
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) { throw 'No se encontro docker' }
$script:AwsArgs = @('--region', $region)
if (-not $env:AWS_ACCESS_KEY_ID) { $script:AwsArgs += @('--profile', $perfil) }

$carpeta = 'cloud_aws/inferir_nube'
# La etiqueta dice de que commit salio la imagen: con cambios sin commitear no seria cierto.
if (git status --porcelain -- $carpeta) { throw "Hay cambios sin commitear en ${carpeta}: haz commit antes de subir la imagen." }
$etiqueta = (git rev-parse --short HEAD).Trim()

$repo = Invoke-Aws cloudformation describe-stacks --stack-name fogcv-bootstrap `
    --query "Stacks[0].Outputs[?OutputKey=='InferirNubeRepositorioUri'].OutputValue" --output text
if (-not $repo -or $repo -eq 'None') { throw 'No se encontro la salida InferirNubeRepositorioUri de fogcv-bootstrap' }
$imagen = "${repo}:$etiqueta"

& $script:Aws ecr describe-images @script:AwsArgs --repository-name fogcv-inferir-nube --image-ids "imageTag=$etiqueta" *> $null
if ($LASTEXITCODE -eq 0) {
    Write-Host "La imagen $etiqueta ya esta en ECR: no se vuelve a subir."
}
else {
    Write-Host "Construyendo $imagen..."
    # Lambda no acepta los manifiestos con atestaciones que agrega buildx: --provenance=false.
    Invoke-Docker buildx build --platform linux/amd64 --provenance=false --load -t $imagen $carpeta

    Write-Host 'Subiendo a ECR...'
    $registro = $repo.Split('/')[0]
    Invoke-Aws ecr get-login-password | & docker login --username AWS --password-stdin $registro
    if ($LASTEXITCODE -ne 0) { throw 'Fallo docker login en ECR' }
    Invoke-Docker push $imagen
}

Write-Host ''
Write-Host 'Listo. En infra\parametros\dev.json va:'
Write-Host "  `"EtiquetaInferirNube=$etiqueta`""
