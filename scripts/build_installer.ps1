[CmdletBinding()]
param(
    [string]$Version = '0.1.0',
    [switch]$SkipDesktopBuild
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot

$uvExe = Join-Path $root 'vendor\tools\uv\uv.exe'
$ffmpegExe = Join-Path $root 'vendor\tools\ffmpeg\ffmpeg.exe'
$makensis = Get-ChildItem (Join-Path $root 'vendor\tools\nsis') -Recurse -Filter 'makensis.exe' -ErrorAction SilentlyContinue |
    Select-Object -First 1 -ExpandProperty FullName
if (!$makensis) {
    $cmd = Get-Command makensis -ErrorAction SilentlyContinue
    if ($cmd) { $makensis = $cmd.Source }
}

foreach ($required in @(
    @{ Name = 'uv.exe'; Path = $uvExe },
    @{ Name = 'ffmpeg.exe'; Path = $ffmpegExe },
    @{ Name = 'makensis.exe'; Path = $makensis }
)) {
    if (!$required.Path -or !(Test-Path -LiteralPath $required.Path)) {
        throw "Falta $($required.Name) en $($required.Path). Prepara vendor\tools antes de compilar el instalador."
    }
}

if (!$SkipDesktopBuild) {
    & (Join-Path $PSScriptRoot 'build_desktop.ps1')
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

$desktopExe = Join-Path $root 'desktop\src-tauri\target\release\scribu.exe'
if (!(Test-Path -LiteralPath $desktopExe -PathType Leaf)) {
    throw "No se encontró $desktopExe."
}

$distDir = Join-Path $root 'dist'
$staging = Join-Path $distDir 'staging'
$pyBuildTmp = Join-Path $distDir '_py_build'
foreach ($p in @($staging, $pyBuildTmp)) {
    if (Test-Path -LiteralPath $p) {
        Remove-Item -Recurse -Force $p
    }
}
New-Item -ItemType Directory -Force -Path $staging, (Join-Path $staging 'bin'), (Join-Path $staging 'config'), (Join-Path $staging '.envs'), (Join-Path $staging 'src'), $pyBuildTmp | Out-Null

# Build a 100% relocatable standalone Python 3.11 + transcribe-cpp (Vulkan/CPU) runtime
$env:UV_PYTHON_INSTALL_DIR = Join-Path $pyBuildTmp 'python'
$env:UV_CACHE_DIR = Join-Path $pyBuildTmp 'cache'
& $uvExe python install 3.11 --no-bin
if ($LASTEXITCODE -ne 0) { throw "uv python install falló (exit $LASTEXITCODE)." }
$pyDir = (Get-ChildItem $env:UV_PYTHON_INSTALL_DIR -Recurse -Filter 'python.exe' | Select-Object -First 1).Directory.FullName
$asrEnv = Join-Path $staging '.envs\asr'
Copy-Item -Path $pyDir -Destination $asrEnv -Recurse -Force
Remove-Item -Force -ErrorAction SilentlyContinue (Join-Path $asrEnv 'EXTERNALLY-MANAGED')

$reqFile = Join-Path $root 'config\requirements-asr.txt'
& $uvExe pip install --system --break-system-packages --python (Join-Path $asrEnv 'python.exe') -r $reqFile
if ($LASTEXITCODE -ne 0) { throw "uv pip install falló (exit $LASTEXITCODE)." }

# Prune unneeded stdlib folders & bytecode caches to keep installer slim
foreach ($rel in @('tcl', 'Lib\test', 'Lib\tkinter', 'Lib\idlelib', 'Lib\ensurepip', 'include', 'libs')) {
    Remove-Item -Recurse -Force -ErrorAction SilentlyContinue (Join-Path $asrEnv $rel)
}
Get-ChildItem -LiteralPath $asrEnv -Recurse -Directory -Filter '__pycache__' -ErrorAction SilentlyContinue |
    Remove-Item -Recurse -Force
Set-Content -Path (Join-Path $asrEnv '.scribu-ready') -Value 'ok' -Encoding ascii
Remove-Item -Recurse -Force $pyBuildTmp

Copy-Item -LiteralPath $desktopExe -Destination (Join-Path $staging 'scribu.exe')
Copy-Item -LiteralPath (Join-Path $root 'LICENSE') -Destination $staging
Copy-Item -LiteralPath (Join-Path $root 'README.md') -Destination $staging
Copy-Item -LiteralPath (Join-Path $root 'scribu.bat') -Destination $staging
Copy-Item -LiteralPath (Join-Path $root 'scribu-ui.bat') -Destination $staging
Copy-Item -LiteralPath $reqFile -Destination (Join-Path $staging 'config')
Copy-Item -LiteralPath $ffmpegExe -Destination (Join-Path $staging 'bin\ffmpeg.exe')

# Copy src/scribu cleanly without __pycache__ or *.pyc
$srcTarget = Join-Path $staging 'src\scribu'
Copy-Item -LiteralPath (Join-Path $root 'src\scribu') -Destination $srcTarget -Recurse
Get-ChildItem -LiteralPath $srcTarget -Recurse -Force |
    Where-Object { ($_.PSIsContainer -and $_.Name -eq '__pycache__') -or $_.Extension -in @('.pyc', '.pyo') } |
    Remove-Item -Recurse -Force

$outFile = Join-Path $distDir "Scribu-$Version-Setup.exe"
$nsi = Join-Path $root 'installer\scribu.nsi'
$icon = Join-Path $root 'desktop\src-tauri\icons\icon.ico'
$license = Join-Path $root 'LICENSE'

& $makensis /V2 `
    "/DAPP_VERSION=$Version" `
    "/DSTAGING_DIR=$staging" `
    "/DOUT_FILE=$outFile" `
    "/DICON_FILE=$icon" `
    "/DLICENSE_FILE=$license" `
    $nsi
if ($LASTEXITCODE -ne 0) {
    throw "makensis falló con código $LASTEXITCODE."
}

Remove-Item -Recurse -Force $staging
$sizeMb = (Get-Item -LiteralPath $outFile).Length / 1MB
Write-Host ("Instalador listo: {0} ({1:N2} MB)" -f $outFile, $sizeMb)
