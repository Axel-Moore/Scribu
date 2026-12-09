# Scribu

Local-first audio and video transcription with speaker diarization, synchronized playback, waveform navigation, and Windows WASAPI recording — running 100% on your own machine with **no accounts, no cloud APIs, no PyTorch bloat, and no Hugging Face token required**.

Powered by **[transcribe.cpp](https://github.com/handy-computer/transcribe.cpp)** (Vulkan GPU + CPU), **Cohere Transcribe 2.0 (GGUF)**, **NVIDIA Nemotron-3-Diarization (GGUF)**, and a lightweight **Tauri v2** desktop shell for Windows.

![Scribu desktop interface](docs/screenshot.png)

## Features

- **100% local & self-contained:** Audio never leaves your machine, and all engines, models (`data/models/`), and sessions (`output/`) stay strictly inside Scribu's own folder. Uninstalling removes everything cleanly.
- **Fast on any GPU or CPU:** Runs natively on **NVIDIA, AMD, and Intel GPUs via Vulkan** plus fast multi-core CPU — transcribing and diarizing 6.5 minutes of audio in **~7 seconds** on a modern GPU.
- **Flexible Cohere Transcribe 2.0 models (14 languages + auto-detect):**
  - **Recommended (`Q8_0` · 2.2 GB):** Near-identical accuracy to BF16 at half the size.
  - **Highest accuracy (`BF16` · 4.0 GB):** Unquantized reference precision for large GPUs.
  - **Lightweight (`Nano Q8_0` · 0.5 GB):** Fast and compact for laptops, small GPUs, or CPU-only PCs.
- **Zero-token speaker diarization:** Uses **Nemotron-3-Diarization (`Q8_0` · 104 MB)** automatically (up to 8 speakers, <1 s on GPU, ~7 s on CPU), plus ASR-only mode (`--no-diarize`).
- **Synchronized editor & player:** Word-level karaoke highlight, clickable/draggable waveform with speaker activity strip, inline text editing, speaker renaming, segment merging, search (`Ctrl+F`), review filters, and permanent session deletion.
- **Native Windows recording (WASAPI):** Record system audio (loopback), microphone, or both mixed into 16 kHz mono WAV and send straight into transcription.
- **Export formats:** `TXT`, `SRT`, `Markdown`, `JSON`, and untouched `Original`, with native Save As dialog and live toggles for timestamps and review markers.
- **Retro hardware UI & bilingual support:** Signature studio-deck interface with English and Spanish UI, automatic OS language detection, and instant language switching.

## Quick Install (Windows x64)

1. Download **`Scribu-0.1.0-Setup.exe`** from [GitHub Releases](https://github.com/Axel-Moore/Scribu/releases).
2. Run the installer and choose your install folder (default: `C:\Program Files\Scribu`).
3. Open **Scribu** — it launches immediately with **no Python, Conda, FFmpeg, Git, or Hugging Face account required**.
4. On your first transcription, Scribu downloads only the models you use once into `<Scribu>\data\models\gguf\`.

> **Windows SmartScreen:** `Scribu-0.1.0-Setup.exe` isn't signed with a paid commercial code-signing certificate, so Windows may show “Windows protected your PC”.
> After verifying the installer against the official SHA-256 published in each GitHub Release, select **More info → Run anyway** to continue.

### Disk Space & Hardware

- **OS:** Windows 10/11 (x64)
- **GPU:** Any Vulkan-capable GPU (NVIDIA, AMD, Intel) recommended; automatic CPU fallback
- **Total disk space after first transcription:**
  - With Cohere 2 Q8 *(recommended)*: **~2.5 GB**
  - With Cohere 2 Nano *(lightweight)*: **~0.8 GB**
  - With Cohere 2 BF16 *(unquantized)*: **~4.4 GB**

## Developer Setup (From Source)

Requirements: Windows x64, Python 3.11 (or Conda/`uv`), FFmpeg on `PATH` (or `FFMPEG_BIN`), and Rust + MSVC Build Tools to build the Tauri desktop launcher.

1. Install the minimal runtime into `.envs\asr`:

```powershell
uv venv --python 3.11 .envs\asr
uv pip install --python .envs\asr\python.exe -r config\requirements-asr.txt
```

2. Build the desktop launcher (`scribu.exe`):

```powershell
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\scripts\build_desktop.ps1
```

3. *(Optional)* Build the Windows NSIS installer (`dist\Scribu-0.1.0-Setup.exe`):

```powershell
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\scripts\build_installer.ps1
```

## CLI & Web UI

```powershell
# Open local web UI in browser
.\scribu-ui.bat

# Transcribe from command line
.\scribu.bat path\to\audio_or_video.mp4 --lang es
```

Common CLI flags:
- `--lang <code>` (`es`, `en`, `fr`, `de`, `it`, `pt`, `ja`, `ko`, `zh`, `ar`, `el`, `nl`, `pl`, `vi`, or `auto`)
- `--model q8|bf16|nano`
- `--diarizer nemotron` *(default; optional `pyannote`/`diarizen` if PyTorch dev env is installed)*
- `--no-diarize` *(transcription only)*
- `--start <mm:ss>` / `--end <mm:ss>` *(trim range)*
- `--enhance-audio` *(FFmpeg highpass + loudnorm preprocessing)*
- `--title "Session name"`
- `--device auto|gpu|cpu`

Run `.\scribu.bat --help` for the full option list.

## Verification

```powershell
$env:PYTHONPATH = 'src'
$env:PYTHONUTF8 = '1'

# Python unit tests
.\.envs\asr\python.exe -m unittest discover -s tests -v

# Desktop launcher tests (no GUI window)
Push-Location desktop/src-tauri
cargo test
Pop-Location
```

## Model Credits & Licenses

Scribu's own source code is licensed under the **[Apache License 2.0](LICENSE)**.

Third-party engines, models, and tools remain subject to their respective licenses:

| Component | Project / Model | License |
| --- | --- | --- |
| Inference Engine | [`handy-computer/transcribe.cpp`](https://github.com/handy-computer/transcribe.cpp) | MIT |
| ASR Models (GGUF) | [`CohereLabs/cohere-transcribe-2.0`](https://huggingface.co/CohereLabs/cohere-transcribe-2.0) & [`cohere-transcribe-2.0-nano`](https://huggingface.co/CohereLabs/cohere-transcribe-2.0-nano) (GGUFs by [`handy-computer`](https://huggingface.co/handy-computer)) | Apache 2.0 |
| Speaker Diarization (GGUF) | [`nvidia/Nemotron-3-Diarization`](https://huggingface.co/nvidia/Nemotron-3-Diarization) (GGUF by [`handy-computer`](https://huggingface.co/handy-computer/Nemotron-3-Diarization-gguf)) | [OpenMDW 1.1](https://openmdw.ai/license/1-1/) |
| Bundled Media Tool | [`FFmpeg`](https://ffmpeg.org/) | GPL / LGPL |
