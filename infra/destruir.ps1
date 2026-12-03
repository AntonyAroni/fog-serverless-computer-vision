# Borra un stack de fogcv, vaciando antes sus buckets (misma logica que destruir.sh).
#
#   infra\destruir.ps1 dev|prod|bootstrap [-Si]
#
# Pide escribir el nombre del stack para confirmar, salvo con -Si.
# En prod las tablas tienen proteccion contra borrado: el borrado falla a proposito.
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('bootstrap', 'dev', 'prod')]
    [string]$Ambiente,
    [switch]$Si
)

function Invoke-Aws {
    & $script:Aws @args @script:AwsArgs
    if ($LASTEXITCODE -ne 0) { throw "Fallo: aws $($args -join ' ')" }
}

$stack = "fogcv-$Ambiente"
$region = if ($env:AWS_REGION) { $env:AWS_REGION } else { 'us-east-1' }
$perfil = if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { 'fogcv' }
$script:Aws = (Get-Command aws.exe -ErrorAction SilentlyContinue).Source
if (-not $script:Aws) { $script:Aws = 'C:\Program Files\Amazon\AWSCLIV2\aws.exe' }
if (-not (Test-Path $script:Aws)) { throw 'No se encontro la AWS CLI v2' }
$script:AwsArgs = @('--region', $region)
if (-not $env:AWS_ACCESS_KEY_ID) { $script:AwsArgs += @('--profile', $perfil) }

# Si el stack no existe, la CLI falla: se consulta la lista de stacks vivos en su lugar.
$vivos = Invoke-Aws cloudformation list-stacks --output text `
    --query "StackSummaries[?StackStatus!='DELETE_COMPLETE' && StackName=='$stack'].StackName"
if (-not $vivos) {
    Write-Host "El stack $stack no existe: no hay nada que borrar."
    exit 0
}

if (-not $Si) {
    $respuesta = Read-Host "Se borrara $stack con todos sus datos. Escribe $stack para confirmar"
    if ($respuesta -ne $stack) { Write-Host 'Cancelado.'; exit 1 }
}

$salidas = if ($Ambiente -eq 'bootstrap') { "'ArtefactosBucket'" } else { "'SnapshotsBucket','PanelBucket'" }
$buckets = Invoke-Aws cloudformation describe-stacks --stack-name $stack --output text `
    --query "Stacks[0].Outputs[?contains([$salidas], OutputKey)].OutputValue"
foreach ($bucket in (-split $buckets)) {
    Write-Host "Vaciando el bucket $bucket..."
    Invoke-Aws s3 rm "s3://$bucket" --recursive --only-show-errors
}

Write-Host "Borrando $stack (tarda unos minutos)..."
Invoke-Aws cloudformation delete-stack --stack-name $stack
& $script:Aws cloudformation wait stack-delete-complete --stack-name $stack @script:AwsArgs
if ($LASTEXITCODE -ne 0) {
    Write-Host 'El borrado fallo. Motivo:'
    Invoke-Aws cloudformation describe-stack-events --stack-name $stack --output text `
        --query "StackEvents[?ResourceStatus=='DELETE_FAILED'].[LogicalResourceId,ResourceStatusReason]"
    exit 1
}
Write-Host "Listo: $stack borrado."
