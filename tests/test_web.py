import http.client
import io
import json
import os
import socket
import struct
import sys
import tempfile
import unittest
import wave
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from subprocess import Popen
from threading import Event, Thread
from unittest.mock import Mock, patch
from urllib.error import HTTPError, URLError
from urllib.parse import quote

from scribu.fusion import export_results, export_transcript
from scribu.recorder import RecorderError
from scribu.web import LATEST_RELEASE_URL, RELEASE_API_URL, REPO_URL, ScribuServer, check_for_update, main


class UpdateCheckTests(unittest.TestCase):
    def setUp(self):
        environment = patch.dict(os.environ)
        environment.start()
        self.addCleanup(environment.stop)
        os.environ.pop("SCRIBU_TEST_LATEST_VERSION", None)

    def test_only_newer_stable_versions_trigger_updates(self):
        for current, tag, latest, available in (
            ("0.1.0", "0.1.1", "0.1.1", True),
            ("0.1.9", "V0.2.0", "0.2.0", True),
            ("0.1.0", "v0.1.0", "0.1.0", False),
            ("0.2.0", "v0.1.1", "0.1.1", False),
            ("0.1.0", "release-0.2.0", None, False),
            ("0.1.0", "v0.2.0-rc.1", None, False),
        ):
            with self.subTest(current=current, tag=tag):
                release_url = f"{REPO_URL}/releases/tag/{tag}"
                payload = {"tag_name": tag, "html_url": release_url}
                fetcher = Mock(return_value=io.BytesIO(json.dumps(payload).encode()))
                self.assertEqual(check_for_update(current, fetcher), {
                    "current_version": current, "latest_version": latest,
                    "update_available": available, "release_url": release_url,
                })
                request = fetcher.call_args.args[0]
                self.assertEqual(request.full_url, RELEASE_API_URL)
                self.assertEqual(request.get_header("User-agent"), f"Scribu/{current}")
                self.assertEqual(request.get_header("Accept"), "application/vnd.github+json")
                self.assertEqual(fetcher.call_args.kwargs, {"timeout": 4})

    def test_preview_override_skips_fetch_and_uses_official_fallback(self):
        fetcher = Mock()
        with patch.dict(os.environ, {"SCRIBU_TEST_LATEST_VERSION": "v0.1.1"}):
            self.assertEqual(check_for_update(fetcher=fetcher), {
                "current_version": "0.1.0", "latest_version": "0.1.1",
                "update_available": True, "release_url": LATEST_RELEASE_URL,
            })
        fetcher.assert_not_called()

    def test_release_metadata_cannot_open_an_external_url(self):
        fetcher = Mock(return_value=io.BytesIO(
            b'{"tag_name":"v0.1.1","html_url":"https://example.com/releases"}'
        ))
        result = check_for_update(fetcher=fetcher)
        self.assertTrue(result["update_available"])
        self.assertEqual(result["release_url"], LATEST_RELEASE_URL)


class WebTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.output = self.root / "output"
        self.samples = self.root / "samples"
        self.samples.mkdir()
        self.run_id = "prueba de audio_20261208_134659"
        self.run_dir = self.output / self.run_id
        self.run_dir.mkdir(parents=True)
        self.url = f"/api/runs/{quote(self.run_id, safe='')}"
        asr = {
            "text": "¿Hola? Adiós.",
            "duration_sec": 1,
            "words": [
                {"text": "¿Hola?", "start": 0.0, "end": 0.4},
                {"text": "Adiós.", "start": 0.5, "end": 0.9},
            ],
        }
        diar = {"turns": [
            {"speaker": "1", "start": 0.0, "end": 0.4},
            {"speaker": "3", "start": 0.5, "end": 0.9},
        ]}
        self.originals = {}
        for name, result in (("asr.json", asr), ("diar.json", diar)):
            self.originals[name] = json.dumps(result).encode("utf-8")
            (self.run_dir / name).write_bytes(self.originals[name])
        export_results(self.run_dir, asr, diar, r"C:\Audio\prueba.wav")
        self.wav = self.run_dir / "audio_procesamiento.wav"
        with wave.open(str(self.wav), "wb") as file:
            file.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
            file.writeframes(bytes(32000))
        (self.samples / "prueba.wav").write_bytes(self.wav.read_bytes())
        self.originals["transcripcion_original.txt"] = (self.run_dir / "transcripcion_original.txt").read_bytes()

        self.server = ScribuServer(("127.0.0.1", 0), self.output, self.samples)
        thread = Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.01})
        thread.start()

        def stop_server():
            self.server.shutdown()
            thread.join()
            self.server.server_close()

        self.addCleanup(stop_server)

    def request(self, method, path, body=None, headers=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)
        headers = dict(headers or {})
        if isinstance(body, dict):
            body = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        try:
            connection.request(method, path, body, headers)
            response = connection.getresponse()
            return response.status, response.headers, response.read()
        finally:
            connection.close()

    def get_json(self, path, status=200):
        code, _, body = self.request("GET", path)
        self.assertEqual(code, status)
        return json.loads(body)

    def assert_originals_unchanged(self):
        for name, content in self.originals.items():
            self.assertEqual((self.run_dir / name).read_bytes(), content)

    def assert_exports(self, speaker, text):
        for extension in ("txt", "srt", "md"):
            status, headers, body = self.request("GET", f"{self.url}/download/{extension}")
            self.assertEqual(status, 200)
            self.assertEqual(headers["Content-Disposition"], f'attachment; filename="transcripcion.{extension}"')
            self.assertIn(speaker, body.decode("utf-8"))
            self.assertIn(text, body.decode("utf-8"))
        status, _, body = self.request("GET", f"{self.url}/download/json")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["segments"][0]["speaker"], speaker)
        self.assertEqual(json.loads(body)["segments"][0]["text"], text)

    def test_index_and_assets(self):
        status, headers, body = self.request("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn("text/html", headers["Content-Type"])
        self.assertEqual(headers["Cache-Control"], "no-store")
        self.assertIn(b'id="audio"', body)
        self.assertIn(b'id="waveform"', body)
        self.assertIn(b'id="job-diarizer"', body)
        self.assertIn(b'id="ui-lang"', body)
        self.assertIn(b'id="record-btn"', body)
        self.assertIn(b'id="record-dialog"', body)
        self.assertIn(b'id="update-banner"', body)
        self.assertIn(b'id="update-dialog"', body)
        language_start = body.index(b'<select name="language" id="job-language">')
        languages = body[language_start:body.index(b"</select>", language_start)]
        for language in (
            b"es", b"auto", b"en", b"fr", b"de", b"it", b"pt", b"nl",
            b"pl", b"el", b"ar", b"zh", b"ja", b"ko", b"vi",
        ):
            self.assertIn(b'value="' + language + b'"', languages)
        self.assertIn(b'value="es" selected', languages)
        self.assertNotIn(b'id="samples"', body)
        self.assertNotIn(b'id="audio-path"', body)
        for marker in (b'id="copy-text"', b'id="search-input"', b'class="advanced-options"', b'id="job-progress"'):
            self.assertIn(marker, body)
        for name in ("app.js", "styles.css"):
            status, headers, _ = self.request("GET", f"/static/{name}")
            self.assertEqual(status, 200)
            self.assertEqual(headers["Cache-Control"], "no-store")
        self.assertEqual(self.request("GET", "/api/runs")[1]["Cache-Control"], "no-store")

    def test_health(self):
        status, headers, body = self.request("GET", "/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(headers["Cache-Control"], "no-store")
        self.assertEqual(headers.get_content_type(), "application/json")
        self.assertEqual(json.loads(body), {"ok": True, "service": "scribu"})

    def test_open_repo_uses_default_browser_and_rejects_cross_site(self):
        with patch("scribu.web.webbrowser.open") as browser:
            status, _, body = self.request("POST", "/api/open-repo", {})
            self.assertEqual((status, json.loads(body)), (200, {"ok": True}))
            status, _, _ = self.request("POST", "/api/open-repo", {}, {"Sec-Fetch-Site": "cross-site"})
            self.assertEqual(status, 403)
            browser.assert_called_once_with(REPO_URL)

    def test_update_check_handles_errors_and_caches_no_update(self):
        for response, error in (
            (None, URLError("offline")),
            (None, TimeoutError("timeout")),
            (None, HTTPError(RELEASE_API_URL, 404, "Not Found", None, None)),
            (io.BytesIO(b"not JSON"), None),
        ):
            with (
                self.subTest(error=error),
                patch.dict(os.environ),
                patch("scribu.web._release_cache", None),
                patch("scribu.web.urlopen", return_value=response, side_effect=error) as fetcher,
            ):
                os.environ.pop("SCRIBU_TEST_LATEST_VERSION", None)
                for _ in range(2):
                    self.assertEqual(self.get_json("/api/update-check"), {
                        "current_version": "0.1.0", "latest_version": None,
                        "update_available": False, "release_url": LATEST_RELEASE_URL,
                    })
                fetcher.assert_called_once()

    def test_open_release_uses_only_official_release_urls(self):
        official = f"{REPO_URL}/releases/tag/v0.1.1"
        for body, expected in (
            (None, LATEST_RELEASE_URL),
            ({}, LATEST_RELEASE_URL),
            ({"url": None}, LATEST_RELEASE_URL),
            ({"url": "https://example.com/releases"}, LATEST_RELEASE_URL),
            ({"url": f"{REPO_URL}/releases-fake"}, LATEST_RELEASE_URL),
            ({"url": f"{REPO_URL}/releases/%2e%2e/issues"}, LATEST_RELEASE_URL),
            ({"url": official}, official),
        ):
            with self.subTest(body=body), patch("scribu.web.webbrowser.open") as browser:
                status, _, response = self.request("POST", "/api/open-release", body)
                self.assertEqual((status, json.loads(response)), (200, {"ok": True}))
                browser.assert_called_once_with(expected)
        with patch("scribu.web.webbrowser.open") as browser:
            status, _, _ = self.request("POST", "/api/open-release", {}, {"Sec-Fetch-Site": "cross-site"})
            self.assertEqual(status, 403)
            browser.assert_not_called()

    def test_recorder_endpoints_and_job_from_saved_wav(self):
        recording = self.output / "_recordings" / "grabacion_20261208_134659.wav"
        recording.parent.mkdir()
        recording.write_bytes(self.wav.read_bytes())
        devices = {
            "available": True, "loopback": [{"id": 0, "name": "PC"}],
            "microphones": [{"id": 1, "name": "Mic"}], "default_loopback": 0, "default_mic": 1,
        }
        idle = {"recording": False, "mode": None, "elapsed_sec": 0.0, "level": 0.0,
                "filename": None, "error": None}
        active = {**idle, "recording": True, "mode": "both", "filename": recording.name}
        saved = {"audio_path": str(recording), "filename": recording.name, "duration_sec": 1.0}
        with patch.object(self.server, "recorder") as recorder:
            recorder.list_devices.return_value = devices
            recorder.status.side_effect = [idle, active]
            recorder.start.return_value = active
            recorder.stop.return_value = saved
            self.assertEqual(self.get_json("/api/recorder/devices"), devices)
            self.assertEqual(self.get_json("/api/recorder/status"), idle)
            args = {"mode": "both", "loopback_device": 0, "mic_device": 1}
            status, _, body = self.request("POST", "/api/recorder/start", args)
            self.assertEqual((status, json.loads(body)), (200, active))
            recorder.start.assert_called_once_with(**args)
            self.assertEqual(self.get_json("/api/recorder/status"), active)
            status, _, body = self.request("POST", "/api/recorder/stop", {})
            self.assertEqual((status, json.loads(body)), (200, saved))
            recorder.stop.assert_called_once_with()
            recorder.stop.side_effect = RecorderError("recordNotActive", "No hay una grabación activa.")
            status, _, body = self.request("POST", "/api/recorder/stop", {})
            self.assertEqual((status, json.loads(body)["code"]), (409, "recordNotActive"))

        launched = Event()
        with patch.object(self.server, "execute_job", side_effect=lambda *_: launched.set()) as execute:
            status, _, body = self.request("POST", "/api/jobs", {
                "audio_path": saved["audio_path"], "language": "en", "speakers": 2,
            })
            self.assertEqual(status, 202)
            self.assertTrue(launched.wait(3))
            job_id, command = execute.call_args.args
            self.assertEqual(job_id, json.loads(body)["job_id"])
            self.assertEqual(Path(command[4]), recording.resolve())

    def test_server_close_closes_recorder(self):
        with patch("scribu.web.AudioRecorder") as recorder:
            with ScribuServer(("127.0.0.1", 0), self.output, self.samples):
                pass
        recorder.return_value.close.assert_called_once_with()

    def test_second_launch_reuses_running_scribu(self):
        args = ["--port", str(self.server.server_port)]
        url = f"http://127.0.0.1:{self.server.server_port}"
        with patch("scribu.web.webbrowser.open") as browser, redirect_stdout(io.StringIO()) as console:
            self.assertEqual(main([*args, "--no-open"]), 0)
            browser.assert_not_called()
            self.assertEqual(main(args), 0)
            browser.assert_called_once_with(url)
        self.assertIn(f"Scribu ya está en ejecución: {url}", console.getvalue())

    def test_occupied_port_without_scribu_reports_error(self):
        with socket.socket() as other, patch("scribu.web.webbrowser.open") as browser, \
                redirect_stderr(io.StringIO()) as console:
            other.bind(("127.0.0.1", 0))
            self.assertEqual(main(["--port", str(other.getsockname()[1])]), 1)
            browser.assert_not_called()
        self.assertIn("No se pudo iniciar Scribu", console.getvalue())

    def test_runs_and_detail(self):
        other = self.output / "otra"
        other.mkdir()
        (self.output / "incompleta").mkdir()
        content = (self.run_dir / "transcripcion.json").read_bytes()
        (other / "transcripcion.json").write_text(
            json.dumps({**json.loads(content), "title": "Entrevista Kojima"}), encoding="utf-8",
        )
        os.utime(other / "transcripcion.json", (1000, 1000))
        run, older = self.get_json("/api/runs")
        self.assertEqual(run["id"], self.run_id)
        self.assertEqual(older["id"], "otra")
        self.assertFalse(older["has_audio"])
        self.assertEqual(run["source_name"], "prueba.wav")
        self.assertEqual(run["title"], "prueba.wav")
        self.assertEqual(older["title"], "Entrevista Kojima")
        self.assertEqual(self.get_json("/api/runs/otra")["title"], "Entrevista Kojima")
        self.assertEqual(run["duration_sec"], 1)
        self.assertTrue(run["has_audio"])
        self.assertEqual(run["stats"]["speakers"], 2)
        detail = self.get_json(self.url)
        self.assertEqual(detail["id"], self.run_id)
        self.assertEqual(detail["title"], "prueba.wav")
        self.assertEqual(detail["audio_url"], f"{self.url}/audio")
        self.assertEqual(detail["stats"], run["stats"])
        self.assertEqual(len(detail["words"]), 2)

    def test_delete_run_removes_directory_history_and_cached_waveform(self):
        self.get_json(f"{self.url}/waveform")
        self.assertTrue(self.server.waveform_cache)
        status, _, body = self.request("POST", f"{self.url}/delete", {})
        self.assertEqual((status, json.loads(body)), (200, {"deleted": self.run_id}))
        self.assertFalse(self.run_dir.exists())
        self.assertEqual(self.get_json("/api/runs"), [])
        self.get_json(self.url, 404)
        self.assertFalse(self.server.waveform_cache)

    def test_delete_run_cleans_managed_upload_and_recording_but_keeps_external(self):
        upload_dir = self.output / "_uploads" / "abc123"
        upload_dir.mkdir(parents=True)
        uploaded = upload_dir / "video.mp4"
        uploaded.write_bytes(b"mp4")
        recording = self.output / "_recordings" / "grabacion_20261208_230000.wav"
        recording.parent.mkdir(parents=True, exist_ok=True)
        recording.write_bytes(self.wav.read_bytes())
        external = self.samples / "prueba.wav"
        for name, source_path in (
            ("sesion_upload", uploaded),
            ("sesion_rec", recording),
            ("sesion_ext", external),
        ):
            run_path = self.output / name
            run_path.mkdir()
            data = json.loads((self.run_dir / "transcripcion.json").read_text(encoding="utf-8"))
            data["source"] = str(source_path)
            (run_path / "transcripcion.json").write_text(json.dumps(data), encoding="utf-8")
            status, _, _ = self.request("POST", f"/api/runs/{name}/delete", {})
            self.assertEqual(status, 200)
            self.assertFalse(run_path.exists())
        self.assertFalse(upload_dir.exists())
        self.assertFalse(recording.exists())
        self.assertTrue(external.is_file())

    def test_delete_run_accepts_empty_body(self):
        status, _, _ = self.request("POST", f"{self.url}/delete")
        self.assertEqual(status, 200)

    def test_delete_missing_run_returns_404(self):
        status, _, body = self.request("POST", "/api/runs/inexistente/delete", {})
        self.assertEqual((status, json.loads(body)), (404, {"error": "Ejecución no encontrada."}))

    def test_delete_run_rejects_path_traversal(self):
        outside = self.samples / "prueba.wav"
        original = outside.read_bytes()
        status, _, _ = self.request("POST", "/api/runs/%2e%2e/delete", {})
        self.assertEqual(status, 400)
        self.assertEqual(outside.read_bytes(), original)
        self.assertTrue(self.run_dir.is_dir())

    def test_delete_run_rejects_cross_site(self):
        status, _, _ = self.request("POST", f"{self.url}/delete", {}, {"Sec-Fetch-Site": "cross-site"})
        self.assertEqual(status, 403)
        self.assertTrue(self.run_dir.is_dir())

    def test_delete_run_reports_files_in_use(self):
        with patch("scribu.web.shutil.rmtree", side_effect=PermissionError):
            status, _, body = self.request("POST", f"{self.url}/delete", {})
        self.assertEqual(status, 409)
        self.assertEqual(json.loads(body), {"error": "No se pudo borrar la sesión porque alguno de sus archivos está en uso."})
        self.assertEqual(self.get_json(self.url)["id"], self.run_id)

    def test_audio_ranges(self):
        path = f"{self.url}/audio"
        original = self.wav.read_bytes()
        size = len(original)
        status, headers, body = self.request("GET", path)
        self.assertEqual((status, body), (200, original))
        self.assertEqual(headers["Accept-Ranges"], "bytes")
        self.assertEqual(headers["Content-Type"], "audio/wav")
        etag = headers["ETag"]
        for spec, first, last in (("0-63", 0, 63), ("-32", size - 32, size - 1), ("32000-", 32000, size - 1)):
            with self.subTest(spec=spec):
                status, headers, body = self.request("GET", path, headers={"Range": f"bytes={spec}", "If-Range": etag})
                self.assertEqual(status, 206)
                self.assertEqual(headers["Content-Range"], f"bytes {first}-{last}/{size}")
                self.assertEqual(headers["Content-Length"], str(last - first + 1))
                self.assertEqual(body, original[first:last + 1])
        status, headers, body = self.request("GET", path, headers={"Range": "bytes=0-63,100-125"})
        self.assertEqual(status, 206)
        self.assertIn("multipart/byteranges", headers["Content-Type"])
        self.assertIn(f"Content-Range: bytes 100-125/{size}".encode(), body)
        self.assertEqual(int(headers["Content-Length"]), len(body))
        status, headers, body = self.request("GET", path, headers={"Range": f"bytes={size}-"})
        self.assertEqual((status, body), (416, b""))
        self.assertEqual(headers["Content-Range"], f"bytes */{size}")
        status, _, body = self.request("GET", path, headers={"Range": "bytes=0-63", "If-Range": '"stale"'})
        self.assertEqual((status, body), (200, original))
        status, headers, body = self.request("HEAD", path)
        self.assertEqual((status, body), (200, b""))
        self.assertEqual(headers["Content-Length"], str(size))

    def test_audio_falls_back_to_cli_filename(self):
        original = self.wav.read_bytes()
        self.wav.rename(self.run_dir / "audio.wav")
        status, _, body = self.request("GET", f"{self.url}/audio")
        self.assertEqual((status, body), (200, original))

    def test_waveform_returns_binned_pcm_and_no_store(self):
        samples = bytearray(32 * 2 * 2)
        struct.pack_into("<hh", samples, 0, 16384, -32768)
        struct.pack_into("<hh", samples, 4, 8192, -4096)
        with wave.open(str(self.wav), "wb") as file:
            file.setparams((2, 2, 32, 0, "NONE", "not compressed"))
            file.writeframes(samples)
        fallback = self.run_dir / "audio.wav"
        fallback.write_bytes((self.samples / "prueba.wav").read_bytes())

        url = f"{self.url}/waveform?bins=32"
        status, headers, body = self.request("GET", url)
        self.assertEqual(status, 200)
        self.assertEqual(headers["Cache-Control"], "no-store")
        payload = json.loads(body)
        self.assertEqual(payload["bins"], 32)
        self.assertEqual(payload["duration"], 1)
        self.assertEqual(payload["peaks"], [1, 0.25] + [0] * 30)
        self.assertTrue(all(0 <= peak <= 1 for peak in payload["peaks"]))
        with patch("scribu.web.waveform_peaks") as compute:
            self.assertEqual(self.get_json(url), payload)
            compute.assert_not_called()
        stat = self.wav.stat()
        with self.wav.open("r+b") as file:
            file.seek(44)
            file.write(bytes(4))
        os.utime(self.wav, ns=(stat.st_atime_ns, stat.st_mtime_ns + 2_000_000_000))
        self.assertEqual(self.get_json(url)["peaks"], [0, 0.25] + [0] * 30)
        self.wav.unlink()
        self.assertEqual(self.get_json(url)["peaks"], [0] * 32)

    def test_waveform_defaults_validation_and_missing_audio(self):
        url = f"{self.url}/waveform"
        self.assertEqual(self.get_json(url), {"bins": 240, "duration": 1, "peaks": [0] * 240})
        self.assertEqual(len(self.get_json(f"{url}?bins=600")["peaks"]), 600)
        for value in ("31", "601", "", "2.5", "240&bins=32"):
            with self.subTest(value=value):
                self.get_json(f"{url}?bins={value}", 400)
        self.wav.unlink()
        self.get_json(url, 404)

    def test_rename_regenerates_exports(self):
        status, _, content = self.request("POST", f"{self.url}/rename", {
            "speaker_map": {"Persona 1": "Juan", "3": "Ana"},
        })
        self.assertEqual(status, 200)
        data = json.loads(content)
        self.assertEqual(data["speaker_names"], {"1": "Juan", "3": "Ana"})
        self.assertEqual([word["speaker"] for word in data["words"]], ["Juan", "Ana"])
        self.assert_exports("Juan", "¿Hola?")
        self.assert_originals_unchanged()

    def test_text_download_options_use_current_transcript_without_writing(self):
        data = self.get_json(self.url)
        data["segments"][0].update(review=True, text="¡Buenos días!")
        export_transcript(self.run_dir, data)
        before = {path.name: path.read_bytes() for path in self.run_dir.glob("*.json")}
        for fmt in ("txt", "md"):
            with self.subTest(fmt=fmt):
                path = self.run_dir / f"transcripcion.{fmt}"
                saved = path.read_bytes()
                url = f"{self.url}/download/{fmt}"
                self.assertEqual(self.request("GET", url)[2], saved)
                self.assertIn(b"[revisar]", saved)
                status, headers, body = self.request("GET", url + "?timestamps=0&review=0")
                self.assertEqual(status, 200)
                self.assertIn(f'transcripcion.{fmt}', headers["Content-Disposition"])
                self.assertIn("¡Buenos días!", body.decode("utf-8"))
                self.assertIn(b"Persona 1", body)
                self.assertNotIn(b"00:00:00.000", body)
                self.assertNotIn(b"[revisar]", body)
                self.assertEqual(path.read_bytes(), saved)
                status, _, en_body = self.request("GET", url + "?lang=en")
                self.assertEqual(status, 200)
                self.assertIn(b"Speaker 1", en_body)
                self.assertNotIn(b"Persona 1", en_body)
        status, _, srt_en = self.request("GET", f"{self.url}/download/srt?lang=en")
        self.assertEqual(status, 200)
        self.assertIn(b"Speaker 1:", srt_en)
        self.assertEqual(self.request("GET", f"{self.url}/download/txt?lang=fr")[0], 400)
        self.assertEqual({name: (self.run_dir / name).read_bytes() for name in before}, before)
        self.assert_originals_unchanged()

    def test_edit_text_in_session_without_diarization(self):
        asr = json.loads(self.originals["asr.json"])
        export_results(self.run_dir, asr, None, "prueba.wav")
        status, _, body = self.request("POST", f"{self.url}/segments", {
            "segments": [{"index": 0, "text": "¿Qué tal? Adiós."}],
        })
        self.assertEqual(status, 200)
        data = json.loads(body)
        self.assertEqual(data["segments"][0]["text"], "¿Qué tal? Adiós.")
        self.assertEqual(data["segments"][0]["speaker"], "")
        self.assertEqual(data["speakers"], [])

    def test_segment_edits_survive_rename_and_reject_stale_writes(self):
        before = self.get_json(self.url)
        status, _, body = self.request("POST", f"{self.url}/segments", {
            "revision": before["revision"],
            "segments": [{"index": 0, "speaker_id": "3", "text": "¡Buenos días!"}],
        })
        self.assertEqual(status, 200)
        data = json.loads(body)
        self.assertEqual(data["segments"][0]["speaker_id"], "3")
        self.assertEqual(data["segments"][0]["start"], before["segments"][0]["start"])
        self.assertEqual(data["words"], before["words"])
        self.assert_exports("Persona 2", "¡Buenos días!")
        status, _, _ = self.request("POST", f"{self.url}/segments", {
            "revision": before["revision"], "segments": [{"index": 0, "text": "Edición antigua"}],
        })
        self.assertEqual(status, 409)
        status, _, _ = self.request("POST", f"{self.url}/rename", {"speaker_map": {"3": "Ana"}})
        self.assertEqual(status, 200)
        self.assert_exports("Ana", "¡Buenos días!")
        self.assert_originals_unchanged()

    def test_merge_regenerates_exports_and_validates_revision_and_index(self):
        before = self.get_json(self.url)
        merge_url = f"{self.url}/merge"
        status, _, body = self.request("POST", merge_url, {"index": 1, "revision": before["revision"]})
        self.assertEqual(status, 200)
        merged = json.loads(body)
        self.assertNotEqual(merged["revision"], before["revision"])
        self.assertEqual(merged, self.get_json(self.url))
        self.assertEqual(merged["stats"]["segments"], 1)
        self.assertEqual([word["speaker_id"] for word in merged["words"]], ["1", "1"])
        self.assertEqual(merged["segments"][0]["end"], 0.9)
        self.assert_exports("Persona 1", "¿Hola? Adiós.")
        self.assertEqual(self.request("POST", merge_url, {"index": 1, "revision": before["revision"]})[0], 409)
        for index in (0, 1, -1, True):
            with self.subTest(index=index):
                self.assertEqual(self.request("POST", merge_url, {"index": index, "revision": merged["revision"]})[0], 400)
        self.assert_originals_unchanged()

    def test_job_reports_structured_progress_as_cli_lines_arrive(self):
        def verify_job(diarize, stages, return_code):
            started, completed = Event(), Event()
            snapshots = []
            execute = self.server.execute_job

            def execute_and_signal(job_id, args):
                try:
                    execute(job_id, args)
                finally:
                    completed.set()

            def stdout():
                if not started.wait(3):
                    return
                yield f"Carpeta de resultados: {self.run_dir}\n"
                for line, *_ in stages:
                    yield line + "\n"
                    snapshots.append(self.get_json(job_url))

            with patch.object(self.server, "execute_job", side_effect=execute_and_signal), \
                    patch("scribu.web.subprocess.Popen") as popen:
                process = popen.return_value.__enter__.return_value
                process.stdout = stdout()
                process.wait.return_value = return_code
                status, _, body = self.request("POST", "/api/jobs", {
                    "audio_path": str(self.samples / "prueba.wav"), "diarize": diarize,
                })
                self.assertEqual(status, 202)
                job_url = f"/api/jobs/{json.loads(body)['job_id']}"
                initial = self.get_json(job_url)
                self.assertEqual((initial["stage"], initial["stage_label"], initial["progress"]),
                                 ("starting", "Iniciando transcripción…", 0.0))
                started.set()
                self.assertTrue(completed.wait(3))

            self.assertEqual(len(snapshots), len(stages))
            for snapshot, (line, stage, label, progress) in zip(snapshots, stages):
                self.assertEqual(snapshot["status"], "running")
                self.assertEqual(snapshot["stage"], stage)
                self.assertEqual(snapshot["stage_label"], label)
                self.assertAlmostEqual(snapshot["progress"], progress)
                self.assertIn(line, snapshot["log"])
            return self.get_json(job_url)

        audio = ("Preparando audio: prueba.wav", "audio", "Preparando audio…", 0.05)
        model = "Ejecutando scribu.workers.asr_cohere: asr.json."
        job = verify_job(True, [
            audio,
            ("Ejecutando scribu.workers.diar_pyannote: diar.json.", "diarization", "Identificando voces…", 0.15),
            ("Detectando turnos de hablantes.", "diarization", "Analizando intervenciones…", 0.25),
            ("Hablantes detectados: 3.", "diarization", "Voces identificadas", 0.35),
            (model, "asr", "Cargando Cohere Transcribe 2…", 0.40),
            ("Transcribiendo bloque 1: 0.00–10.00 s de 20.00 s.", "asr", "Transcribiendo bloque 1 (50 %)…", 0.69),
            ("Exportación completada.", "export", "Guardando resultados…", 0.99),
        ], 0)
        self.assertEqual((job["stage"], job["stage_label"], job["progress"]),
                         ("done", "Transcripción completada", 1.0))
        job = verify_job(False, [
            audio,
            (model, "asr", "Cargando Cohere Transcribe 2…", 0.15),
            ("Transcribiendo bloque 1: 0.00-5.00 s de 20.00 s.", "asr", "Transcribiendo bloque 1 (25 %)…", 0.375),
        ], 1)
        self.assertEqual((job["stage"], job["stage_label"]), ("error", "Error durante la transcripción"))
        self.assertAlmostEqual(job["progress"], 0.375)
        cpp_worker = "Ejecutando scribu.workers.asr_transcribe_cpp: asr.json."
        transcribing = "Transcribiendo audio con Cohere 2 Q8."
        job = verify_job(True, [
            audio,
            ("Ejecutando scribu.workers.diar_nemotron: diar.json.", "diarization", "Identificando voces…", 0.15),
            ("Descargando modelo Nemotron 3: 0 % (0.0/100.0 MB)", "download", "Descargando Nemotron 3 (0 %)…", 0.15),
            ("Descargando modelo Nemotron 3: 100 % (100.0/100.0 MB)", "download", "Descargando Nemotron 3 (100 %)…", 0.24),
            ("Hablantes detectados: 3.", "diarization", "Voces identificadas", 0.35),
            (cpp_worker, "asr", "Cargando Cohere Transcribe 2…", 0.45),
            ("Descargando modelo Cohere 2 Q8: 0 % (0.0/2000.0 MB)", "download", "Descargando Cohere 2 Q8 (0 %)…", 0.45),
            ("Descargando modelo Cohere 2 Q8: 50 % (1000.0/2000.0 MB)", "download", "Descargando Cohere 2 Q8 (50 %)…", 0.545),
            (transcribing, "asr", "Transcribiendo audio…", 0.65),
        ], 0)
        self.assertEqual(job["progress"], 1.0)
        job = verify_job(False, [
            audio,
            (cpp_worker, "asr", "Cargando Cohere Transcribe 2…", 0.15),
            ("Descargando modelo Cohere 2 Q8: 100 %", "download", "Descargando Cohere 2 Q8 (100 %)…", 0.44),
            (transcribing, "asr", "Transcribiendo audio…", 0.45),
        ], 0)
        self.assertEqual(job["progress"], 1.0)

    def test_traversal_and_cross_origin_are_rejected(self):
        for url in (
            "/api/runs/%2e%2e", "/api/runs/%2e%2e%2fother", "/api/runs/..%5cother",
            "/api/runs/%252e%252e", "/static/../fusion.py", "/static/%2e%2e%5cfusion.py",
        ):
            with self.subTest(url=url):
                self.assertIn(self.request("GET", url)[0], (400, 404))
        status, _, _ = self.request("POST", f"{self.url}/rename", {"speaker_map": {"1": "Juan"}}, {
            "Origin": "http://example.test",
        })
        self.assertEqual(status, 403)

    def test_samples_upload_and_job(self):
        samples = self.get_json("/api/samples")
        self.assertEqual(samples, [{"name": "prueba.wav", "audio_path": str(self.samples / "prueba.wav")}])
        status, _, body = self.request(
            "POST", "/api/upload?filename=grabaci%C3%B3n.wav", self.wav.read_bytes(),
            {"Content-Type": "application/octet-stream"},
        )
        self.assertEqual(status, 201)
        uploaded = Path(json.loads(body)["audio_path"])
        self.assertEqual(uploaded.parent.parent, self.output / "_uploads")
        self.assertEqual(uploaded.read_bytes(), self.wav.read_bytes())
        completed = Event()
        execute = self.server.execute_job
        stub_command = [
            sys.executable, "-c",
            f"print({f'Carpeta de resultados: {self.run_dir}'!r}); print('Exportación completada.')",
        ]

        def execute_and_signal(job_id, args):
            try:
                execute(job_id, args)
            finally:
                completed.set()

        with patch.object(self.server, "execute_job", side_effect=execute_and_signal), \
                patch("scribu.web.subprocess.Popen", side_effect=lambda _, **kwargs: Popen(stub_command, **kwargs)) as popen:
            session = {"title": "Entrevista Kojima", "start": "00:01.25", "end": "00:00:03", "diarize": False}
            for options in (
                {}, {"enhance_audio": False}, {"enhance_audio": True}, session,
                {"device": "auto"}, {"device": "cuda"}, {"device": "cpu"}, {"device": "gpu"}, {"device": "vulkan"},
                {"model": "bf16"}, {"model": "full"}, {"model": "nano"},
                {"diarizer": "diarizen"}, {"diarizer": "pyannote_exclusive"}, {"diarizer": "pyannote_standard"},
            ):
                with self.subTest(options=options):
                    completed.clear()
                    popen.reset_mock()
                    status, _, body = self.request(
                        "POST", "/api/jobs", {"audio_path": str(uploaded), **options},
                    )
                    self.assertEqual(status, 202)
                    self.assertTrue(completed.wait(3))
                    popen.assert_called_once()
                    command = popen.call_args.args[0]
                    self.assertEqual(command[1:4], ["-u", "-m", "scribu.cli"])
                    self.assertEqual(command[command.index("--device") + 1], options.get("device", "auto"))
                    self.assertEqual(command[command.index("--model") + 1], options.get("model", "q8"))
                    self.assertEqual("--enhance-audio" in command, options.get("enhance_audio", False))
                    self.assertEqual("--no-diarize" in command, not options.get("diarize", True))
                    if options.get("diarize", True):
                        expected_diarizer = options.get("diarizer", "nemotron")
                        index = command.index("--diarizer")
                        if expected_diarizer in ("nemotron", "diarizen"):
                            self.assertEqual(command[index:index + 2], ["--diarizer", expected_diarizer])
                            self.assertNotIn("--pyannote-mode", command)
                        else:
                            self.assertEqual(command[index:index + 4], [
                                "--diarizer", "pyannote", "--pyannote-mode", expected_diarizer.split("_", 1)[1],
                            ])
                    else:
                        self.assertNotIn("--diarizer", command)
                        self.assertNotIn("--pyannote-mode", command)
                    if options == session:
                        self.assertIn(f"--title={session['title']}", command)
                        self.assertEqual(command[command.index("--start") + 1], session["start"])
                        self.assertEqual(command[command.index("--end") + 1], session["end"])
                    job_id = json.loads(body)["job_id"]
                    job = self.get_json(f"/api/jobs/{job_id}")
                    self.assertEqual(job["status"], "done")
                    self.assertEqual(job["run_id"], self.run_id)
                    self.assertIn("Exportación completada.", job["log"])

            popen.reset_mock()
            for options in (
                {"speakers": 9}, {"enhance_audio": "true"}, {"diarize": "false"}, {"diarizer": "otro"},
                {"title": 12}, {"start": "-1"}, {"start": "1:30", "end": 90},
                {"device": "otro"},
            ):
                with self.subTest(options=options):
                    status, _, _ = self.request(
                        "POST", "/api/jobs", {"audio_path": str(uploaded), **options},
                    )
                    self.assertEqual(status, 400)
            popen.assert_not_called()
