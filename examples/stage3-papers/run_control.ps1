#requires -Version 7
param(
    [Parameter(Mandatory)][string]$Evidence,
    [string]$Python = 'python',
    [string]$Rde = 'rde'
)

$ErrorActionPreference = 'Stop'
$env:RDE_REGISTRY = Join-Path $Evidence 'science/control/registry'
& $Python "$PSScriptRoot/run_science.py" control $Evidence --prepare-control
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
$science = Join-Path $Evidence 'science/control'
foreach ($solver in 'ode1', 'ode2', 'ode4') {
    $output = Join-Path $science "$solver-direct"
    if (-not (Test-Path -LiteralPath (Join-Path $output 'study.json'))) {
        & "$PSScriptRoot/../run-lorenz-native.ps1" -Study (Join-Path $science "stage3-lorenz-$solver.json") -Output $output -Rde $Rde
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    }
}
& $Python "$PSScriptRoot/run_science.py" control $Evidence
exit $LASTEXITCODE
