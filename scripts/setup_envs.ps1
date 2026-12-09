[CmdletBinding()]
param(
    [string]$CondaExe = "$env:USERPROFILE\anaconda3\Scripts\conda.exe"
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$diarizenRevision = '844f5555b0a98acd0931511fc641a8c5b8ba92c7'
$transformersRevision = 'eb51461bd0f9510663fb2e7a0bc73dbd29222d7e'

function Invoke-Checked {
    param([string]$Executable, [string[]]$Arguments)

    & $Executable @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "$Executable $($Arguments -join ' ') failed (exit $LASTEXITCODE)."
    }
}

function Initialize-Environment {
    param([string]$Prefix, [string]$PythonVersion)

    $pythonExe = Join-Path $Prefix 'python.exe'
    if (!(Test-Path -LiteralPath $pythonExe -PathType Leaf)) {
        # pkgs/main supplies both Python versions on Windows; no need for R or MSYS2.
        Invoke-Checked $CondaExe @(
            'create', '--prefix', $Prefix, "python=$PythonVersion", 'pip', '-y',
            '--override-channels', '-c', 'https://repo.anaconda.com/pkgs/main'
        )
    }
    Invoke-Checked $pythonExe @(
        '-c', "import sys; sys.exit(0 if sys.version.startswith('$PythonVersion.') else 'Expected Python $PythonVersion')"
    )
}

function Install-Pip {
    param([string]$PythonExe, [string[]]$Packages)

    Invoke-Checked $PythonExe (@(
        '-m', 'pip', '--disable-pip-version-check', 'install', '--progress-bar', 'off'
    ) + $Packages)
}

$asr = Join-Path $root '.envs\asr'
$diar = Join-Path $root '.envs\diar'
$asrPython = Join-Path $asr 'python.exe'
$diarPython = Join-Path $diar 'python.exe'
$vendor = Join-Path $root 'vendor\DiariZen'
$pyannote = Join-Path $vendor 'pyannote-audio'
$constraints = Join-Path $root 'config\constraints-diar.txt'

Initialize-Environment $asr '3.11'
Install-Pip $asrPython @(
    'torch==2.8.0+cu128', 'torchaudio==2.8.0+cu128',
    '--index-url', 'https://download.pytorch.org/whl/cu128'
)
Install-Pip $asrPython @(
    "transformers[torch,audio] @ git+https://github.com/huggingface/transformers@$transformersRevision",
    'accelerate', 'soundfile', 'sentencepiece', 'protobuf', 'librosa', 'pyannote.audio>=4.0',
    'pyaudiowpatch'
)
Invoke-Checked $asrPython @('-m', 'pip', 'check')

Initialize-Environment $diar '3.10'
if (!(Test-Path -LiteralPath $vendor)) {
    Invoke-Checked 'git' @('clone', 'https://github.com/BUTSpeechFIT/DiariZen.git', $vendor)
    Invoke-Checked 'git' @('-C', $vendor, 'checkout', '--detach', $diarizenRevision)
}
$installedRevision = Invoke-Checked 'git' @('-C', $vendor, 'rev-parse', 'HEAD')
if ($installedRevision -ne $diarizenRevision) {
    throw "Expected DiariZen revision $diarizenRevision in $vendor; found $installedRevision."
}
# At the pinned revision only dscore is a submodule; pyannote-audio is in-tree.
Invoke-Checked 'git' @('-C', $vendor, 'submodule', 'update', '--init', '--recursive')

Install-Pip $diarPython @('pip', 'setuptools<81', 'wheel')
Install-Pip $diarPython @(
    'torch==2.1.1+cu121', 'torchvision==0.16.1+cu121', 'torchaudio==2.1.1+cu121',
    '--index-url', 'https://download.pytorch.org/whl/cu121', '-c', $constraints
)
# Inference subset of requirements.txt (no training, notebooks or scoring tools).
# The vendored pyannote package declares its remaining dependencies.
Install-Pip $diarPython @(
    '-c', $constraints, 'accelerate', 'einops', 'librosa', 'numpy', 'onnxruntime',
    'pyyaml', 'requests>=2.32.4', 'scipy', 'soundfile', 'toml', 'tqdm', '-e', $vendor
)
Install-Pip $diarPython @('--no-build-isolation', '-c', $constraints, '-e', $pyannote)
Invoke-Checked $diarPython @('-m', 'pip', 'check')
