"""Visor local de Scribu, con edición y lanzamiento de transcripciones."""

import argparse
from array import array
from collections import OrderedDict, deque
from datetime import datetime, timezone
from decimal import Decimal
from email.utils import formatdate
from hashlib import sha256
from http.client import HTTPConnection, HTTPException
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path, PureWindowsPath
import re
import shutil
import socket
import subprocess
import sys
from threading import Lock, Thread
from urllib.parse import parse_qs, quote, unquote, urlsplit
from urllib.request import Request, urlopen
from uuid import uuid4
import wave
import webbrowser

from scribu import __version__, configure_local_caches, suppress_windows_error_dialogs
from scribu.audio import parse_trim
from scribu.fusion import (
    AMBIGUOUS, MIN_SPEAKER_SEC, UNASSIGNED, export_transcript, merge_segment_with_previous,
    reexport_from_dir, render_md, render_txt,
)
from scribu.recorder import AudioRecorder, RecorderError

suppress_windows_error_dialogs()
configure_local_caches()

STATIC = Path(__file__).with_name("static")
STATIC_TYPES = {
    "index.html": "text/html; charset=utf-8",
    "styles.css": "text/css; charset=utf-8",
    "app.js": "text/javascript; charset=utf-8",
}
DOWNLOADS = {
    "txt": ("transcripcion.txt", "text/plain"),
    "srt": ("transcripcion.srt", "application/x-subrip"),
    "md": ("transcripcion.md", "text/markdown"),
    "json": ("transcripcion.json", "application/json"),
    "original": ("transcripcion_original.txt", "text/plain"),
}
MEDIA = {
    ".aac", ".aif", ".aiff", ".avi", ".flac", ".m4a", ".m4b", ".m4v", ".mkv",
    ".mov", ".mp3", ".mp4", ".mpeg", ".ogg", ".opus", ".wav", ".webm", ".wma", ".wmv",
}
TRANSCRIPT = "transcripcion.json"
REPO_URL = "https://github.com/Axel-Moore/Scribu"
RELEASES_URL = f"{REPO_URL}/releases"
LATEST_RELEASE_URL = f"{RELEASES_URL}/latest"
RELEASE_API_URL = "https://api.github.com/repos/Axel-Moore/Scribu/releases/latest"
_release_lock = Lock()
_release_cache = None
BLOCK_SIZE = 65536
JOB_STAGES = (
    ("Preparando audio:", "audio", "Preparando audio…", 0.05),
    ("Ejecutando scribu.workers.diar_", "diarization", "Identificando voces…", 0.15),
    ("Detectando turnos de hablantes.", "diarization", "Analizando intervenciones…", 0.25),
    ("Hablantes detectados:", "diarization", "Voces identificadas", 0.35),
    ("Exportación completada.", "export", "Guardando resultados…", 0.99),
)
ASR_BLOCK = re.compile(r"Transcribiendo bloque (\d+): ([0-9.]+)[–-]([0-9.]+) s de ([0-9.]+) s")
MODEL_DOWNLOAD = re.compile(r"Descargando modelo (.+): (100|[0-9]{1,2}) %")


class APIError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def _parse_version(tag: str) -> tuple[int, ...] | None:
    """Accept only stable X.Y.Z tags, optionally prefixed with v or V."""
    match = re.fullmatch(r"[vV]?([0-9]+)\.([0-9]+)\.([0-9]+)", tag.strip())
    if match is None:
        return None
    try:
        return tuple(map(int, match.groups()))
    except ValueError:
        return None


def _release_url(url):
    if not isinstance(url, str) or not url.startswith(RELEASES_URL) or re.search(r"[\x00-\x20\x7f\\]", url):
        return LATEST_RELEASE_URL
    suffix = url[len(RELEASES_URL):]
    if suffix and suffix[0] not in "/?#":
        return LATEST_RELEASE_URL
    path = unquote(urlsplit(url).path)
    if "\\" in path or {".", ".."}.intersection(path.split("/")):
        return LATEST_RELEASE_URL
    return url


def _fetch_latest_release(current_version, fetcher):
    request = Request(RELEASE_API_URL, headers={
        "User-Agent": f"Scribu/{current_version}",
        "Accept": "application/vnd.github+json",
    })
    try:
        with fetcher(request, timeout=4) as response:
            data = json.load(response)
    except (OSError, HTTPException, ValueError, RecursionError):
        return None, LATEST_RELEASE_URL
    if not isinstance(data, dict):
        return None, LATEST_RELEASE_URL
    tag = data.get("tag_name")
    if not isinstance(tag, str) or data.get("prerelease") or data.get("draft"):
        return None, LATEST_RELEASE_URL
    return _parse_version(tag), _release_url(data.get("html_url"))


def check_for_update(current_version=__version__, fetcher=None):
    global _release_cache

    override = os.environ.get("SCRIBU_TEST_LATEST_VERSION")
    if override is not None:
        latest, release_url = _parse_version(override), LATEST_RELEASE_URL
    elif fetcher is not None:
        latest, release_url = _fetch_latest_release(current_version, fetcher)
    else:
        with _release_lock:
            if _release_cache is None:
                _release_cache = _fetch_latest_release(current_version, urlopen)
            latest, release_url = _release_cache

    current = _parse_version(current_version)
    return {
        "current_version": current_version,
        "latest_version": ".".join(map(str, latest)) if latest is not None else None,
        "update_available": latest is not None and current is not None and latest > current,
        "release_url": release_url,
    }


def job_progress(line, diarize, *, asr_started=False):
    for prefix, stage, label, progress in JOB_STAGES:
        if line.startswith(prefix):
            return stage, label, progress
    if line.startswith("Ejecutando scribu.workers.asr_cohere"):
        return "asr", "Cargando Cohere Transcribe 2…", 0.40 if diarize else 0.15
    if line.startswith("Ejecutando scribu.workers.asr_transcribe_cpp"):
        return "asr", "Cargando Cohere Transcribe 2…", 0.45 if diarize else 0.15
    if line.startswith("Transcribiendo audio con "):
        return "asr", "Transcribiendo audio…", 0.65 if diarize else 0.45
    match = MODEL_DOWNLOAD.match(line)
    if match:
        label, pct = match.groups()
        if not diarize:
            start, end = 0.15, 0.44
        elif asr_started:
            start, end = 0.45, 0.64
        else:
            start, end = 0.15, 0.24
        return "download", f"Descargando {label} ({pct} %)…", start + (end - start) * int(pct) / 100
    match = ASR_BLOCK.match(line)
    if match:
        block, _, end, total = match.groups()
        try:
            end, total = float(end), float(total)
        except ValueError:
            return None
        part = min(1.0, end / total) if 0 < total < float("inf") else 0.0
        start = 0.42 if diarize else 0.18
        return "asr", f"Transcribiendo bloque {block} ({int(part * 100)} %)…", start + (0.96 - start) * part
    return None


def valid_name(name):
    return (
        0 < len(name) <= 255 and name not in {".", ".."}
        and not name.endswith((" ", "."))
        and not re.search(r'[<>:"/\\|?*\x00-\x1f]', name)
        and not PureWindowsPath(name).is_reserved()
    )


def local_file(directory, name):
    path = directory / name
    if path.resolve().parent == directory and path.is_file():
        return path
    return None


def audio_file(directory):
    return local_file(directory, "audio_procesamiento.wav") or local_file(directory, "audio.wav")


def waveform_peaks(file, bins):
    with wave.open(file, "rb") as wav:
        if wav.getsampwidth() != 2:
            raise APIError(422, "La forma de onda requiere audio WAV PCM de 16 bits.")
        frames = wav.getnframes()
        try:
            import numpy as np
        except ImportError:
            np = None
        peaks = []
        frame_width = wav.getnchannels() * 2
        for index in range(bins):
            count = (index + 1) * frames // bins - index * frames // bins
            raw = wav.readframes(count)
            if len(raw) != count * frame_width:
                raise APIError(422, "El archivo WAV está incompleto.")
            if not raw:
                peaks.append(0.0)
                continue
            if np is not None:
                samples = np.frombuffer(raw, dtype="<i2")
                peak = max(-int(samples.min()), int(samples.max()))
            else:
                samples = array("h", raw)
                if sys.byteorder == "big":
                    samples.byteswap()
                peak = max(-min(samples), max(samples))
            peaks.append(round(peak / 32768, 4))
        return {"bins": len(peaks), "duration": frames / wav.getframerate(), "peaks": peaks}


def read_transcript(directory):
    path = local_file(directory, TRANSCRIPT)
    if path is None:
        raise APIError(404, "Ejecución no encontrada.")
    content = path.read_bytes()
    return json.loads(content), sha256(content).hexdigest()


def byte_ranges(header, size):
    """Devuelve rangos inclusivos, [] si no son satisfacibles y None para ignorarlos."""
    unit, separator, spec = header.partition("=")
    if not separator or unit.lower() != "bytes":
        return None
    parts = spec.split(",")
    if len(parts) > 16:
        return None
    ranges = []
    for part in parts:
        match = re.fullmatch(r"([0-9]*)-([0-9]*)", part.strip())
        if not match or not any(match.groups()):
            return None
        first, last = match.groups()
        if max(len(first), len(last)) > 20:
            return None
        if first:
            start = int(first)
            end = int(last) if last else size - 1
            if last and end < start:
                return None
        else:
            suffix = int(last)
            start, end = max(0, size - suffix), size - 1
        if start < size:
            ranges.append((start, min(end, size - 1)))
    return ranges


def update_segments(data, changes):
    if not isinstance(changes, list):
        raise APIError(400, "Indica una lista de segmentos.")
    segments = data["segments"]
    names = data.get("speaker_names", data.get("speakers", {}))
    seen = set()
    for position, change in enumerate(changes):
        if not isinstance(change, dict):
            raise APIError(400, "Segmento inválido.")
        index = change.get("index", position)
        if "index" not in change and len(changes) != len(segments):
            raise APIError(400, "Incluye el índice de cada segmento que quieras editar.")
        if type(index) is not int or not 0 <= index < len(segments) or index in seen:
            raise APIError(400, "Índice de segmento inválido o repetido.")
        seen.add(index)
        segment = segments[index]
        if "text" in change:
            text = change["text"]
            if not isinstance(text, str) or not text.strip():
                raise APIError(400, "El texto de la intervención no puede estar vacío.")
            segment["text"] = text.strip()
        if "speaker" not in change and "speaker_id" not in change:
            continue
        if data.get("diarization_enabled") is False:
            raise APIError(400, "Esta sesión no tiene diarización.")
        speaker = change.get("speaker", segment["speaker"])
        speaker_id = change.get("speaker_id")
        if type(speaker_id) is int:
            speaker_id = str(speaker_id)
        current_id = segment.get("speaker_id")
        changed_name = speaker != segment["speaker"] and speaker_id == current_id
        if "speaker_id" in change and not changed_name:
            if isinstance(speaker_id, str) and speaker_id in names:
                speaker = names[speaker_id]
            elif speaker_id is not None or speaker not in (AMBIGUOUS, UNASSIGNED):
                raise APIError(400, "ID de hablante desconocido.")
        elif speaker in (AMBIGUOUS, UNASSIGNED):
            speaker_id = None
        else:
            matching_ids = [key for key, name in names.items() if name == speaker]
            if len(matching_ids) != 1:
                raise APIError(400, "Selecciona un hablante por ID.")
            speaker_id = matching_ids[0]
        if (speaker, speaker_id) != (segment["speaker"], segment.get("speaker_id")):
            segment.setdefault("original_speaker_id", segment.get("speaker_id"))
            segment.setdefault("original_speaker", segment["speaker"])
            segment.update(speaker=speaker, speaker_id=speaker_id)


class ScribuServer(ThreadingHTTPServer):
    allow_reuse_address = os.name != "nt"

    def server_bind(self):
        if os.name == "nt":
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()

    def __init__(self, address, output=Path("output"), samples=Path("samples")):
        self.output = Path(output).resolve()
        self.samples = Path(samples).resolve()
        self.recorder = AudioRecorder(self.output / "_recordings")
        self.edit_lock = Lock()
        self.job_lock = Lock()
        self.waveform_lock = Lock()
        self.waveform_cache = OrderedDict()
        self.jobs = {}
        self.allowed_hosts = {address[0].lower(), "localhost", "127.0.0.1"}
        super().__init__(address, ScribuHandler)

    def server_close(self):
        try:
            super().server_close()
        finally:
            self.recorder.close()

    def run_dir(self, run_id):
        if not valid_name(run_id) or run_id in ("_uploads", "_recordings"):
            raise APIError(400, "ID de ejecución inválido.")
        directory = self.output / run_id
        if directory.resolve().parent != self.output or not local_file(directory, TRANSCRIPT):
            raise APIError(404, "Ejecución no encontrada.")
        return directory

    def list_runs(self):
        runs = []
        if not self.output.is_dir():
            return runs
        for directory in self.output.iterdir():
            try:
                directory = self.run_dir(directory.name)
                data, _ = read_transcript(directory)
                modified = (directory / TRANSCRIPT).stat().st_mtime
                audio = audio_file(directory)
                duration = data.get("asr", {}).get("duration_sec")
                if duration is None and audio:
                    try:
                        with wave.open(str(audio), "rb") as wav:
                            duration = wav.getnframes() / wav.getframerate()
                    except (EOFError, wave.Error):
                        pass
                if duration is None:
                    duration = max((segment["end"] for segment in data["segments"]), default=0)
                source_name = PureWindowsPath(data["source"]).name
                runs.append((modified, {
                    "id": directory.name,
                    "source_name": source_name,
                    "title": data.get("title") or source_name,
                    "duration_sec": duration,
                    "stats": data["stats"],
                    "has_audio": audio is not None,
                    "modified_at": datetime.fromtimestamp(modified, timezone.utc).isoformat(),
                }))
            except (APIError, OSError, ValueError, KeyError, TypeError):
                continue
        return [run for _, run in sorted(runs, key=lambda item: (item[0], item[1]["id"]), reverse=True)]

    def job_command(self, data):
        audio_path = data.get("audio_path")
        if not isinstance(audio_path, str) or not audio_path:
            raise APIError(400, "Selecciona un archivo de audio o vídeo.")
        source = Path(audio_path)
        if not source.is_absolute() and (self.samples / source).is_file():
            source = self.samples / source
        source = source.resolve()
        if not source.is_file():
            raise APIError(400, "No se encuentra el archivo de entrada.")
        language = data.get("language", "es")
        speakers = data.get("speakers", 0)
        minimum = data.get("min_speaker_sec", MIN_SPEAKER_SEC)
        enhance_audio = data.get("enhance_audio", False)
        diarize = data.get("diarize", True)
        diarizer = data.get("diarizer", "nemotron")
        title = data.get("title")
        if not isinstance(language, str) or not re.fullmatch(r"(?:auto|[a-zA-Z]{2,3}(?:-[a-zA-Z0-9]{2,8})?)", language):
            raise APIError(400, "Indica un código de idioma válido o «auto».")
        if type(speakers) is not int or not 0 <= speakers <= 8:
            raise APIError(400, "El número de voces debe estar entre 0 y 8.")
        if type(minimum) not in (int, float) or not 0 <= minimum <= sys.float_info.max:
            raise APIError(400, "El mínimo de segundos debe ser finito y no negativo.")
        if not isinstance(enhance_audio, bool):
            raise APIError(400, "La opción enhance_audio debe ser booleana.")
        if not isinstance(diarize, bool):
            raise APIError(400, "La opción diarize debe ser booleana.")
        if diarizer not in ("nemotron", "pyannote_exclusive", "pyannote_standard", "diarizen"):
            raise APIError(400, "Motor de diarización inválido.")
        if title is not None and (not isinstance(title, str) or any(ord(char) < 32 for char in title)):
            raise APIError(400, "Indica un nombre de sesión válido.")
        if title:
            title = title.strip()
            title.encode("utf-8")
        start, end = data.get("start"), data.get("end")
        try:
            start_sec, end_sec = parse_trim(start, end)
        except ValueError as error:
            raise APIError(400, str(error)) from error
        command = [
            sys.executable, "-u", "-m", "scribu.cli", str(source), "--out", str(self.output),
            "--language", language, "--speakers", str(speakers), "--min-speaker-sec", str(minimum),
        ]
        for option, choices in (
            ("model", ("q8", "bf16", "full", "nano")),
            ("mode", ("verbatim", "clean")),
            ("device", ("auto", "gpu", "vulkan", "cuda", "cpu")),
        ):
            value = data.get(option, choices[0])
            if value not in choices:
                raise APIError(400, f"Opción inválida: {option}.")
            command.extend((f"--{option}", value))
        if enhance_audio:
            command.append("--enhance-audio")
        if not diarize:
            command.append("--no-diarize")
        elif diarizer in ("nemotron", "diarizen"):
            command.extend(("--diarizer", diarizer))
        else:
            command.extend(("--diarizer", "pyannote", "--pyannote-mode", diarizer.split("_", 1)[1]))
        if title:
            command.append(f"--title={title}")
        for option, value, seconds in (("--start", start, start_sec), ("--end", end, end_sec)):
            if seconds is not None:
                timecode = value.strip() if isinstance(value, str) else format(Decimal(str(value)), "f")
                command.extend((option, timecode))
        return command

    def start_job(self, data):
        command = self.job_command(data)
        with self.job_lock:
            if any(job["status"] == "running" for job in self.jobs.values()):
                raise APIError(409, "Ya hay una transcripción en curso.")
            job_id = uuid4().hex
            self.jobs[job_id] = {
                "status": "running", "run_id": None, "log": deque(maxlen=150),
                "stage": "starting", "stage_label": "Iniciando transcripción…", "progress": 0.0,
            }
            Thread(target=self.execute_job, args=(job_id, command), daemon=True).start()
        return self.job_status(job_id)

    def job_status(self, job_id):
        with self.job_lock:
            job = self.jobs.get(job_id)
            if job is None:
                raise APIError(404, "Trabajo no encontrado.")
            return {**job, "job_id": job_id, "log": list(job["log"])}

    def execute_job(self, job_id, command):
        job = self.jobs[job_id]
        diarize = "--no-diarize" not in command
        asr_started = False
        status = "error"
        run_id = None
        try:
            with subprocess.Popen(
                command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, encoding="utf-8", errors="replace",
                env={**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"},
            ) as process:
                for line in process.stdout:
                    line = line.rstrip("\r\n")
                    prefix = "Carpeta de resultados: "
                    if line.startswith(prefix):
                        directory = Path(line[len(prefix):])
                        if directory.parent == self.output:
                            run_id = directory.name
                    update = job_progress(line, diarize, asr_started=asr_started)
                    with self.job_lock:
                        job["log"].append(line)
                        if update:
                            stage, label, progress = update
                            asr_started |= stage == "asr"
                            if stage == "download" or progress >= job["progress"]:
                                job.update(stage=stage, stage_label=label, progress=max(job["progress"], progress))
                if process.wait() == 0:
                    if run_id is None:
                        raise RuntimeError("La CLI no informó la carpeta de resultados.")
                    self.run_dir(run_id)
                    status = "done"
        except (OSError, APIError, RuntimeError) as error:
            with self.job_lock:
                job["log"].append(str(error))
        finally:
            with self.job_lock:
                job.update(status=status, run_id=run_id, stage=status)
                if status == "done":
                    job.update(stage_label="Transcripción completada", progress=1.0)
                else:
                    job["stage_label"] = "Error durante la transcripción"


class ScribuHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.dispatch()

    do_HEAD = do_GET

    def do_POST(self):
        self.dispatch()

    def dispatch(self):
        try:
            host = self.headers.get("Host", "")
            authority = urlsplit(f"//{host}")
            if authority.hostname not in self.server.allowed_hosts or authority.netloc != host:
                raise APIError(403, "Host no permitido.")
            origin = self.headers.get("Origin")
            if self.command == "POST" and (
                (origin and origin.lower() != f"http://{host.lower()}")
                or self.headers.get("Sec-Fetch-Site") == "cross-site"
            ):
                raise APIError(403, "Origen no permitido.")
            self.route(urlsplit(self.path))
        except APIError as error:
            self.send_json({"error": str(error)}, error.status)
        except RecorderError as error:
            status = {
                "recordAlreadyActive": 409, "recordNotActive": 409,
                "recordUnavailable": 503, "recordFailed": 500,
            }.get(error.code, 400)
            self.send_json({"error": str(error), "code": error.code}, status)
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            pass
        except (ValueError, UnicodeError):
            self.send_json({"error": "Solicitud o datos inválidos."}, 400)
        except (OSError, KeyError, TypeError) as error:
            self.log_error("%s", error)
            self.send_json({"error": "No se pudo completar la operación."}, 500)

    def route(self, url):
        parts = [unquote(part, errors="strict") for part in url.path.split("/")[1:]]
        if self.command == "POST":
            if parts == ["api", "open-repo"]:
                webbrowser.open(REPO_URL)
                return self.send_json({"ok": True})
            if parts == ["api", "open-release"]:
                url = self.read_json(optional=True).get("url")
                webbrowser.open(_release_url(url))
                return self.send_json({"ok": True})
            if parts == ["api", "jobs"]:
                return self.send_json(self.server.start_job(self.read_json()), 202)
            if parts == ["api", "upload"]:
                return self.upload(url.query)
            if parts == ["api", "recorder", "start"]:
                data = self.read_json()
                return self.send_json(self.server.recorder.start(
                    mode=data.get("mode", "system"), loopback_device=data.get("loopback_device"),
                    mic_device=data.get("mic_device"),
                ))
            if parts == ["api", "recorder", "stop"]:
                return self.send_json(self.server.recorder.stop())
        else:
            if parts == [""]:
                return self.serve_static("index.html")
            if len(parts) == 2 and parts[0] == "static":
                return self.serve_static(parts[1])
            if parts == ["api", "health"]:
                return self.send_json({"ok": True, "service": "scribu"})
            if parts == ["api", "update-check"]:
                return self.send_json(check_for_update())
            if parts == ["api", "recorder", "devices"]:
                return self.send_json(self.server.recorder.list_devices())
            if parts == ["api", "recorder", "status"]:
                return self.send_json(self.server.recorder.status())
            if parts == ["api", "runs"]:
                with self.server.edit_lock:
                    runs = self.server.list_runs()
                return self.send_json(runs)
            if parts == ["api", "samples"]:
                samples = self.server.samples
                files = [
                    {"name": file.name, "audio_path": str(file)}
                    for file in sorted(samples.iterdir(), key=lambda item: item.name.casefold())
                    if file.suffix.lower() in MEDIA and local_file(samples, file.name)
                ] if samples.is_dir() else []
                return self.send_json(files)
            if len(parts) == 3 and parts[:2] == ["api", "jobs"]:
                return self.send_json(self.server.job_status(parts[2]))
        if len(parts) >= 3 and parts[:2] == ["api", "runs"]:
            directory = self.server.run_dir(parts[2])
            tail = parts[3:]
            if self.command == "POST":
                if tail == ["delete"]:
                    return self.delete_run(directory)
                if tail in (["rename"], ["segments"], ["merge"]):
                    return self.edit(directory, tail[0])
            elif not tail:
                with self.server.edit_lock:
                    payload = self.run_payload(directory)
                return self.send_json(payload)
            elif tail == ["audio"]:
                return self.serve_file(audio_file(directory), "audio/wav", ranges=True)
            elif tail == ["waveform"]:
                return self.waveform(directory, url.query)
            elif len(tail) == 2 and tail[0] == "download" and tail[1] in DOWNLOADS:
                return self.download(directory, tail[1], url.query)
        raise APIError(404, "Ruta no encontrada.")

    def cleanup_managed_source(self, source):
        if not isinstance(source, str) or not source.strip():
            return
        try:
            source_path = Path(source).resolve()
        except OSError:
            return
        uploads = (self.server.output / "_uploads").resolve()
        recordings = (self.server.output / "_recordings").resolve()
        is_upload = source_path.parent.parent == uploads
        is_recording = source_path.parent == recordings
        if not (is_upload or is_recording):
            return
        for entry in self.server.output.iterdir():
            try:
                other = self.server.run_dir(entry.name)
                other_data, _ = read_transcript(other)
                other_source = other_data.get("source")
                if isinstance(other_source, str) and Path(other_source).resolve() == source_path:
                    return
            except (APIError, OSError, ValueError, KeyError, json.JSONDecodeError):
                continue
        if is_upload:
            shutil.rmtree(source_path.parent, ignore_errors=True)
        elif is_recording:
            try:
                source_path.unlink(missing_ok=True)
            except OSError:
                pass

    def delete_run(self, directory):
        with self.server.edit_lock:
            directory = self.server.run_dir(directory.name)
            try:
                data, _ = read_transcript(directory)
                source = data.get("source")
            except (OSError, ValueError, json.JSONDecodeError):
                source = None
            with self.server.waveform_lock:
                try:
                    shutil.rmtree(directory)
                except OSError as error:
                    raise APIError(
                        409, "No se pudo borrar la sesión porque alguno de sus archivos está en uso.",
                    ) from error
                cache = self.server.waveform_cache
                for key in [key for key, (path, _) in cache.items() if path.is_relative_to(directory)]:
                    del cache[key]
            self.cleanup_managed_source(source)
        return self.send_json({"deleted": directory.name})

    def waveform(self, directory, query):
        values = parse_qs(query, keep_blank_values=True).get("bins", ["240"])
        if len(values) != 1 or not re.fullmatch(r"[0-9]{1,3}", values[0]) or not 32 <= int(values[0]) <= 600:
            raise APIError(400, "bins debe ser un entero entre 32 y 600.")
        bins = int(values[0])
        path = audio_file(directory)
        if path is None:
            raise APIError(404, "Archivo de audio no encontrado.")
        cache = self.server.waveform_cache
        try:
            with path.open("rb") as file:
                stat = os.fstat(file.fileno())
                key = (directory.name, stat.st_mtime_ns, stat.st_size, bins)
                with self.server.waveform_lock:
                    cached = cache.get(key)
                    if cached is not None and cached[0] == path:
                        cache.move_to_end(key)
                    else:
                        cached = None
                if cached is None:
                    payload = waveform_peaks(file, bins)
                    with self.server.waveform_lock:
                        if path.is_file():
                            cache[key] = (path, payload)
                            cache.move_to_end(key)
                            if len(cache) > 32:
                                cache.popitem(last=False)
                else:
                    payload = cached[1]
        except FileNotFoundError:
            raise APIError(404, "Archivo de audio no encontrado.") from None
        except (wave.Error, EOFError):
            raise APIError(422, "El archivo no es un WAV PCM válido.") from None
        return self.send_json(payload)

    def run_payload(self, directory):
        data, revision = read_transcript(directory)
        has_audio = audio_file(directory) is not None
        return {
            **data, "id": directory.name, "has_audio": has_audio, "revision": revision,
            "title": data.get("title") or PureWindowsPath(data["source"]).name,
            "audio_url": f"/api/runs/{quote(directory.name, safe='')}/audio" if has_audio else None,
        }

    def edit(self, directory, operation):
        request = self.read_json()
        with self.server.edit_lock:
            data, revision = read_transcript(directory)
            if "revision" in request and request["revision"] != revision:
                raise APIError(409, "La transcripción cambió. Vuelve a cargarla antes de guardar.")
            if operation == "rename":
                if data.get("diarization_enabled") is False:
                    raise APIError(400, "Esta sesión no tiene diarización.")
                mapping = request.get("speaker_map")
                names = data.get("speaker_names", data.get("speakers", {}))
                if not isinstance(mapping, dict) or any(
                    (key not in names and key not in names.values())
                    or not isinstance(value, str) or not value.strip()
                    or any(ord(char) < 32 for char in value)
                    for key, value in mapping.items()
                ):
                    raise APIError(400, "Indica nombres válidos para hablantes existentes.")
                reexport_from_dir(
                    directory, {key: value.strip() for key, value in mapping.items()},
                    preserve_edits=True,
                )
            elif operation == "merge":
                try:
                    merge_segment_with_previous(data, request.get("index"))
                except ValueError as error:
                    raise APIError(400, str(error)) from error
                export_transcript(directory, data)
            else:
                update_segments(data, request.get("segments"))
                export_transcript(directory, data)
            response = self.run_payload(directory)
        self.send_json(response)

    def body_length(self, mime, limit):
        if self.headers.get_content_type() != mime:
            raise APIError(415, f"Se requiere {mime}.")
        lengths = self.headers.get_all("Content-Length", [])
        if self.headers.get("Transfer-Encoding") or len(lengths) != 1 or not lengths[0].isdigit():
            raise APIError(411, "Se requiere una longitud de contenido válida.")
        if len(lengths[0]) > 12 or int(lengths[0]) > limit:
            raise APIError(413, "El contenido supera el límite permitido.")
        self.connection.settimeout(30)
        return int(lengths[0])

    def read_json(self, *, optional=False):
        if optional and not self.headers.get("Transfer-Encoding"):
            if self.headers.get_all("Content-Length", []) in ([], ["0"]):
                return {}
        length = self.body_length("application/json", 8 * 1024**2)
        body = self.rfile.read(length)
        if len(body) != length:
            raise APIError(400, "Solicitud incompleta.")
        data = json.loads(body)
        if not isinstance(data, dict):
            raise APIError(400, "Se requiere un objeto JSON.")
        return data

    def upload(self, query):
        name = parse_qs(query).get("filename", [""])[0]
        if not valid_name(name) or Path(name).suffix.lower() not in MEDIA:
            raise APIError(400, "Nombre o formato de archivo no admitido.")
        remaining = self.body_length("application/octet-stream", 2 * 1024**3)
        if not remaining:
            raise APIError(400, "El archivo está vacío.")
        uploads = self.server.output / "_uploads"
        uploads.mkdir(parents=True, exist_ok=True)
        if uploads.resolve() != uploads:
            raise APIError(400, "Carpeta de subidas inválida.")
        folder = uploads / uuid4().hex
        folder.mkdir()
        path = folder / name
        try:
            with path.open("xb") as file:
                while remaining:
                    block = self.rfile.read(min(remaining, BLOCK_SIZE))
                    if not block:
                        raise APIError(400, "Subida incompleta.")
                    file.write(block)
                    remaining -= len(block)
        except (OSError, APIError):
            path.unlink(missing_ok=True)
            folder.rmdir()
            raise
        self.send_json({"audio_path": str(path)}, 201)

    def send_json(self, value, status=200):
        body = json.dumps(value, ensure_ascii=False).encode("utf-8")
        self.start_response(status, "application/json; charset=utf-8", len(body))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def start_response(self, status, mime, size):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(size))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'; base-uri 'none'")

    def serve_static(self, name):
        if name not in STATIC_TYPES:
            raise APIError(404, "Archivo no encontrado.")
        self.serve_file(STATIC / name, STATIC_TYPES[name])

    def _localize_speaker(self, label, lang):
        if lang != "en" or not isinstance(label, str):
            return label
        match = re.fullmatch(r"Persona (\d+)", label)
        if match:
            return f"Speaker {match.group(1)}"
        return {"DUDOSO": "REVIEW", "SIN_ASIGNAR": "UNASSIGNED"}.get(label, label)

    def download(self, directory, fmt, query):
        name, mime = DOWNLOADS[fmt]
        options = parse_qs(query, keep_blank_values=True)
        lang_values = options.get("lang", ["es"])
        if len(lang_values) != 1 or lang_values[0] not in ("es", "en"):
            raise APIError(400, "La opción lang debe ser es o en.")
        lang = lang_values[0]
        # Windows no permite sustituir un archivo mientras el visor lo mantiene abierto.
        with self.server.edit_lock:
            if fmt in ("txt", "md"):
                data, _ = read_transcript(directory)
            else:
                path = local_file(directory, name)
                if path is None:
                    raise APIError(404, "Archivo no encontrado.")
                body = path.read_bytes()
        if fmt in ("txt", "md"):
            timestamps, review = (options.get(key, ["1"]) for key in ("timestamps", "review"))
            if timestamps not in (["0"], ["1"]) or review not in (["0"], ["1"]):
                raise APIError(400, "Las opciones timestamps y review deben ser 0 o 1.")
            if lang == "en":
                data = {
                    **data,
                    "segments": [
                        {**segment, "speaker": self._localize_speaker(segment.get("speaker"), lang)}
                        for segment in data.get("segments", [])
                    ],
                }
            render = render_txt if fmt == "txt" else render_md
            text = render(data, include_timestamps=timestamps == ["1"], include_review=review == ["1"])
            if text and not text.endswith("\n"):
                text += "\n"
            body = text.replace("\n", os.linesep).encode("utf-8")
            mime += "; charset=utf-8"
        elif fmt == "srt" and lang == "en":
            text = body.decode("utf-8")
            text = re.sub(r"(?m)^Persona (\d+): ", r"Speaker \1: ", text)
            text = re.sub(r"(?m)^DUDOSO: ", "REVIEW: ", text)
            text = re.sub(r"(?m)^SIN_ASIGNAR: ", "UNASSIGNED: ", text)
            body = text.encode("utf-8")
        self.start_response(200, mime, len(body))
        self.send_header("Content-Disposition", f'attachment; filename="{name}"')
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def serve_file(self, path, mime, *, ranges=False):
        if path is None or not path.is_file():
            raise APIError(404, "Archivo no encontrado.")
        with path.open("rb") as file:
            stat = os.fstat(file.fileno())
            size = stat.st_size
            etag = f'"{stat.st_mtime_ns:x}-{size:x}"'
            modified = formatdate(stat.st_mtime, usegmt=True)
            requested = None
            if ranges and self.command == "GET" and self.headers.get("If-Range", etag) in (etag, modified):
                requested = byte_ranges(self.headers.get("Range", ""), size)
            status, length, content_type = 200, size, mime
            headers = []
            if ranges:
                headers.extend((("Accept-Ranges", "bytes"), ("ETag", etag), ("Last-Modified", modified)))
            chunks = []
            if requested == []:
                status, length = 416, 0
                headers.append(("Content-Range", f"bytes */{size}"))
            elif requested:
                status = 206
                if len(requested) == 1:
                    start, end = requested[0]
                    length = end - start + 1
                    headers.append(("Content-Range", f"bytes {start}-{end}/{size}"))
                else:
                    boundary = uuid4().hex
                    content_type = f"multipart/byteranges; boundary={boundary}"
                    closing = f"--{boundary}--\r\n".encode("ascii")
                    for start, end in requested:
                        prefix = (
                            f"--{boundary}\r\nContent-Type: {mime}\r\n"
                            f"Content-Range: bytes {start}-{end}/{size}\r\n\r\n"
                        ).encode("ascii")
                        chunks.append((prefix, start, end - start + 1))
                    length = sum(len(prefix) + count + 2 for prefix, _, count in chunks) + len(closing)
            self.start_response(status, content_type, length)
            for name, value in headers:
                self.send_header(name, value)
            self.end_headers()
            if self.command == "HEAD" or status == 416:
                return
            if chunks:
                for prefix, start, count in chunks:
                    self.wfile.write(prefix)
                    self.copy_bytes(file, start, count)
                    self.wfile.write(b"\r\n")
                self.wfile.write(closing)
            else:
                self.copy_bytes(file, requested[0][0] if requested else 0, length)

    def copy_bytes(self, file, start, remaining):
        file.seek(start)
        while remaining:
            block = file.read(min(remaining, BLOCK_SIZE))
            if not block:
                break
            self.wfile.write(block)
            remaining -= len(block)


def _scribu_is_running(host, port):
    connection = HTTPConnection(host, port, timeout=1)
    try:
        connection.request("GET", "/")
        response = connection.getresponse()
        if response.status != 200:
            return False
        # Reconoce también instancias anteriores al iniciar una versión nueva.
        index = response.read(16384)
        return b"<title>Scribu " in index and b'id="job-form"' in index
    except (OSError, HTTPException):
        return False
    finally:
        connection.close()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--output", type=Path, default=Path("output"))
    parser.add_argument("--samples", type=Path, default=Path("samples"))
    parser.add_argument("--no-open", action="store_true", help="No abrir el navegador al iniciar.")
    args = parser.parse_args(argv)
    browser_host = "127.0.0.1" if args.host in ("", "0.0.0.0") else args.host
    try:
        server = ScribuServer((args.host, args.port), args.output, args.samples)
    except OSError as error:
        if args.port and _scribu_is_running(browser_host, args.port):
            url = f"http://{browser_host}:{args.port}"
            print(f"Scribu ya está en ejecución: {url}", flush=True)
            if not args.no_open:
                webbrowser.open(url)
            return 0
        print(f"No se pudo iniciar Scribu en {browser_host}:{args.port}: {error}", file=sys.stderr)
        return 1
    with server:
        url = f"http://{browser_host}:{server.server_port}"
        print(f"Scribu: {url}", flush=True)
        if not args.no_open:
            Thread(target=webbrowser.open, args=(url,), daemon=True).start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
