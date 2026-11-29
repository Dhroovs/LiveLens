param(
    [ValidateSet('start','stop','status')] [string] $Action = 'status',
    [ValidateSet('core','streaming','full')] [string] $Profile = 'streaming'
)
$ErrorActionPreference = 'Stop'
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    $services = @('kafka', 'postgres', 'kafka-init')
    if ($Profile -eq 'streaming' -or $Profile -eq 'full') { $services += 'spark' }
    if ($Profile -eq 'full') { $services += @('minio', 'kafka-ui') }
    switch ($Action) {
        'start' { docker compose --profile $Profile up -d --wait @services }
        'stop' { docker compose --profile $Profile stop @services }
        'status' { docker compose --profile $Profile ps @services }
    }
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
