[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$cargo = Get-Command cargo.exe -CommandType Application -ErrorAction SilentlyContinue
if ($cargo) {
    $cargoExe = $cargo.Path
} else {
    $cargoExe = Join-Path $env:USERPROFILE '.cargo\bin\cargo.exe'
}

$desktop = Join-Path (Split-Path -Parent $PSScriptRoot) 'desktop\src-tauri'
Push-Location -LiteralPath $desktop
try {
    & $cargoExe build --release --target-dir target
    if ($LASTEXITCODE -ne 0) {
        throw "cargo build --release failed (exit $LASTEXITCODE)."
    }
    $exe = Get-Item -LiteralPath 'target\release\scribu.exe'
    Write-Output $exe.FullName
} finally {
    Pop-Location
}
