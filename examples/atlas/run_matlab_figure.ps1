#requires -Version 7
param(
    [Parameter(Mandatory)][string]$FigureSpec,
    [Parameter(Mandatory)][string]$Output,
    [string]$Python = 'python',
    [string]$Matlab = $env:RDE_MATLAB
)

$ErrorActionPreference = 'Stop'
if (-not $Matlab) {
    $Matlab = (Get-Command matlab -CommandType Application).Source
}
$source = (Resolve-Path -LiteralPath $FigureSpec).Path
& $Python -m rde.figure_matlab prepare $Output --input $source
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
$destination = (Resolve-Path -LiteralPath $Output).Path
Push-Location -LiteralPath $destination
try {
    & $Matlab -wait -logfile matlab-figure.log -batch 'rde_render_figure'
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
} finally {
    Pop-Location
}
& $Python -m rde.figure_matlab collect $destination | Out-Null
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Write-Output (Join-Path $destination 'manifest.json')
