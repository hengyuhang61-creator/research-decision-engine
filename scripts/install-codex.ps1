[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$InstallRoot,
    [string]$Wheel,
    [string]$PaperAtlas,
    [string]$WritingReference,
    [switch]$RegisterStandaloneMcp,
    [switch]$RemoveLegacyStandaloneMcp
)

$ErrorActionPreference = 'Stop'
if ($RegisterStandaloneMcp -and $RemoveLegacyStandaloneMcp) {
    throw 'Choose either standalone registration or legacy removal.'
}
function Assert-NativeSuccess {
    if ($LASTEXITCODE -ne 0) { throw "Native command failed with exit code $LASTEXITCODE" }
}
function Write-Manifest($Path, $Data) {
    $Data | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $Path -Encoding utf8NoBOM
}

$source = Split-Path -Parent $PSScriptRoot
$target = [IO.Path]::GetFullPath($InstallRoot)
$version = [regex]::Match((Get-Content -Raw "$source/pyproject.toml"), '(?m)^version = "([A-Za-z0-9.]+)"').Groups[1].Value
if (!$version) { throw 'Could not find the RDE package version.' }
$wheelName = "research_decision_engine-$version-py3-none-any.whl"
$workspace = Join-Path $target 'codex-workspace'
$marketplace = Join-Path $target 'codex-marketplace'
$catalog = Join-Path $marketplace '.agents/plugins'
$plugin = Join-Path $marketplace 'plugins/research-decision-engine'
$runtime = Join-Path $target "runtime/$version"
$python = Join-Path $runtime 'Scripts/python.exe'
$server = Join-Path $runtime 'Scripts/rde-mcp.exe'
$skills = Join-Path $plugin 'skills'
$bin = Join-Path $plugin 'bin'
foreach ($directory in @($workspace, $catalog, $skills, $bin)) {
    New-Item -ItemType Directory -Path $directory -Force | Out-Null
}
if (!$Wheel) {
    $dist = Join-Path $target 'dist'
    $Wheel = Join-Path $dist $wheelName
    uv build --wheel --out-dir $dist $source
    Assert-NativeSuccess
}
$Wheel = (Resolve-Path -LiteralPath $Wheel).ProviderPath
if ((Split-Path -Leaf $Wheel) -ne $wheelName) {
    throw "Expected $wheelName to match this checkout."
}
if (!(Test-Path -LiteralPath $python)) {
    uv venv --python 3.13 $runtime
    Assert-NativeSuccess
}
uv pip install --python $python "$Wheel[mcp,science,atlas]"
Assert-NativeSuccess
$installedVersion = & $python -c "from importlib.metadata import version; print(version('research-decision-engine'))"
Assert-NativeSuccess
if ($installedVersion -ne $version) { throw "Installed unexpected RDE version $installedVersion." }
$pluginVersion = $version -replace '\.dev(\d+)$', '-dev.$1' -replace 'rc(\d+)$', '-rc.$1'
$packagedSkills = & $python -c 'import json; from rde.cli import SKILL_PACKAGES; from pathlib import Path; import rde; print(json.dumps({name: str(Path(rde.__file__).parent / folder) for name, folder in SKILL_PACKAGES.items()}))'
Assert-NativeSuccess
foreach ($entry in ($packagedSkills | ConvertFrom-Json -AsHashtable).GetEnumerator()) {
    $destination = Join-Path $skills $entry.Key
    New-Item -ItemType Directory -Path $destination -Force | Out-Null
    Get-ChildItem -LiteralPath $entry.Value -Force | Copy-Item -Destination $destination -Recurse -Force
}
# uv generates this launcher with a reference to the dedicated venv's Python.
# Ship the launcher inside the plugin so Codex can resolve it within its cache.
Copy-Item -LiteralPath $server -Destination $bin -Force
$project = 'https://github.com/hengyuhang61-creator/research-decision-engine'
Write-Manifest (Join-Path $plugin 'plugin.json') @{
    '$schema' = 'https://agent-plugins.org/schemas/1.0.0/plugin.schema.json'
    name = 'research-decision-engine'
    version = $pluginVersion
    description = 'Plan and execute source-grounded research with professional methods, native tools and editable artifacts.'
    author = @{ name = 'Research Decision Engine contributors'; url = $project }
}
$environment = @{ RDE_MCP_WORKSPACE = $workspace }
if ($PaperAtlas) { $environment.RDE_PAPER_ATLAS = (Resolve-Path -LiteralPath $PaperAtlas).ProviderPath }
if ($WritingReference) { $environment.RDE_WRITING_REFERENCE = (Resolve-Path -LiteralPath $WritingReference).ProviderPath }
Write-Manifest (Join-Path $plugin 'mcp.json') @{
    '$schema' = 'https://agent-plugins.org/schemas/1.0.0/mcp.schema.json'
    mcpServers = @{ rde_research = @{ type = 'stdio'; command = './bin/rde-mcp.exe'; env = $environment } }
}
Write-Manifest (Join-Path $catalog 'marketplace.json') @{
    name = 'rde-local'
    interface = @{ displayName = 'Research Decision Engine' }
    plugins = @(@{
        name = 'research-decision-engine'
        source = @{ source = 'local'; path = './plugins/research-decision-engine' }
        policy = @{ installation = 'AVAILABLE'; authentication = 'ON_INSTALL' }
        category = 'Productivity'
    })
}
codex plugin marketplace add $marketplace --json
Assert-NativeSuccess
codex plugin add research-decision-engine@rde-local --json
Assert-NativeSuccess

if ($RegisterStandaloneMcp) {
    $mcpArgs = @('mcp', 'add', 'rde')
    foreach ($key in $environment.Keys) {
        $mcpArgs += @('--env', "$key=$($environment[$key])")
    }
    codex @mcpArgs -- $server
    Assert-NativeSuccess
}

if ($RemoveLegacyStandaloneMcp) {
    $legacy = codex mcp list --json | ConvertFrom-Json
    Assert-NativeSuccess
    $owned = $legacy | Where-Object { $_.name -eq 'rde' }
    $legacyServer = Join-Path $target 'installed/Scripts/rde-mcp.exe'
    if ($owned -and $owned.transport.command -eq $legacyServer -and !$owned.transport.args) {
        codex mcp remove rde
        Assert-NativeSuccess
    } elseif ($owned) {
        Write-Warning 'Kept the standalone rde server because it is configured for another installation.'
    }
}
