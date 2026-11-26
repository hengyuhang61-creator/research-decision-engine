#requires -Version 7
param(
    [Parameter(Mandatory)][string]$Study,
    [Parameter(Mandatory)][string]$Output,
    [switch]$Replay,
    [string]$Rde = 'rde'
)

$ErrorActionPreference = 'Stop'
$matlab = $env:RDE_MATLAB
if (-not $matlab) {
    $matlab = (Get-Command matlab -CommandType Application).Source
}
$matlab = (Resolve-Path -LiteralPath $matlab).Path
$env:RDE_MATLAB = $matlab
$launch = @('handoff', $Study, $Output)
if ($Replay) {
    $launch += '--replay'
}
& $Rde @launch | Out-Null
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}

$destination = (Resolve-Path -LiteralPath $Output).Path
$handoff = Get-Content -LiteralPath (Join-Path $destination 'handoff.json') -Raw | ConvertFrom-Json
$nativeHash = (Get-FileHash -LiteralPath $matlab -Algorithm SHA256).Hash.ToLowerInvariant()
$scriptFiles = @('rde_lorenz.m', 'benchmark.json', 'lorenz-table1.csv')
foreach ($branch in $handoff.plan.branches) {
    if ($branch.capability -ne 'simulink-lorenz') {
        throw "This host runner handles the declared Simulink Lorenz capability."
    }
    $adapter = Join-Path $destination "adapters/$($branch.capability)"
    $directory = Join-Path $destination "branches/$($branch.id)"
    foreach ($name in $scriptFiles) {
        Copy-Item -LiteralPath (Join-Path $adapter $name) -Destination $directory
    }

    Push-Location -LiteralPath $directory
    try {
        $env:RDE_CONTROL_BRANCH = $directory
        $env:RDE_CONTROL_REQUEST = Join-Path $directory 'request.json'
        $clock = [System.Diagnostics.Stopwatch]::StartNew()
        & $matlab -wait -logfile matlab-native.log -batch "cd(getenv('RDE_CONTROL_BRANCH')); rde_lorenz(getenv('RDE_CONTROL_REQUEST'));"
        $nativeExit = $LASTEXITCODE
        $clock.Stop()
        if (Test-Path -LiteralPath 'matlab-native.log' -PathType Leaf) {
            Copy-Item -LiteralPath 'matlab-native.log' -Destination 'adapter.log'
        } else {
            Set-Content -LiteralPath 'adapter.log' -Value "MATLAB exit $nativeExit. No native log was written."
        }
        @{
            returncode = $nativeExit
            wall_seconds = $clock.Elapsed.TotalSeconds
            executables = @{matlab = @{file = (Split-Path -Leaf $matlab); sha256 = $nativeHash}}
        } | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath 'host-receipt.json' -Encoding utf8NoBOM
    } finally {
        Pop-Location
    }
}
& $Rde collect $destination
exit $LASTEXITCODE
