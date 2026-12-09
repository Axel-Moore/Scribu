#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::env;
use std::ffi::OsString;
use std::fs::{self, OpenOptions};
use std::io::{self, BufRead, BufReader, Read, Write};
use std::net::{Ipv4Addr, SocketAddr, TcpListener, TcpStream};
use std::os::windows::ffi::{OsStrExt, OsStringExt};
use std::os::windows::fs::OpenOptionsExt;
use std::os::windows::io::{AsRawHandle, FromRawHandle, OwnedHandle};
use std::os::windows::process::CommandExt;
use std::path::{Path, PathBuf};
use std::process::{Child, Command, ExitCode, ExitStatus, Stdio};
use std::ptr;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::Mutex;
use std::thread;
use std::time::{Duration, Instant};

use tauri::{AppHandle, Manager, RunEvent, Url, WebviewWindow, WindowEvent};
use windows_sys::Win32::System::JobObjects::{
    AssignProcessToJobObject, CreateJobObjectW, JobObjectExtendedLimitInformation,
    SetInformationJobObject, JOBOBJECT_EXTENDED_LIMIT_INFORMATION,
    JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE,
};
use windows_sys::Win32::System::Threading::CREATE_NO_WINDOW;
use windows_sys::Win32::UI::WindowsAndMessaging::{MessageBoxW, MB_ICONERROR, MB_OK};

const PYTHON: &str = ".envs/asr/python.exe";
const READY_MARKER: &str = ".envs/asr/.scribu-ready";
const UV_EXE: &str = "bin/uv.exe";
const REQUIREMENTS: &str = "config/requirements-asr.txt";
const WEB_MODULE: &str = "src/scribu/web.py";
const HEALTH_INTERVAL: Duration = Duration::from_millis(100);
const STARTUP_TIMEOUT: Duration = Duration::from_secs(30);

fn is_project_root(path: &Path) -> bool {
    path.join(WEB_MODULE).is_file() && (path.join(PYTHON).is_file() || path.join(UV_EXE).is_file())
}

fn needs_bootstrap(root: &Path) -> bool {
    root.join(UV_EXE).is_file()
        && (!root.join(PYTHON).is_file() || !root.join(READY_MARKER).is_file())
}

fn strip_verbatim_prefix(path: PathBuf) -> PathBuf {
    let wide: Vec<u16> = path.as_os_str().encode_wide().collect();
    let prefix: Vec<u16> = r"\\?\".encode_utf16().collect();
    let unc_prefix: Vec<u16> = r"UNC\".encode_utf16().collect();
    match wide.strip_prefix(prefix.as_slice()) {
        Some(rest) if rest.starts_with(&unc_prefix) => {
            let unc: Vec<u16> = r"\\"
                .encode_utf16()
                .chain(rest[unc_prefix.len()..].iter().copied())
                .collect();
            OsString::from_wide(&unc).into()
        }
        Some(rest) => OsString::from_wide(rest).into(),
        None => path,
    }
}

fn find_project_root(start: &Path) -> Option<PathBuf> {
    start
        .ancestors()
        .find(|path| is_project_root(path))
        .map(Path::to_path_buf)
}

fn resolve_project_root() -> Option<PathBuf> {
    env::var_os("SCRIBU_ROOT")
        .map(PathBuf::from)
        .filter(|root| is_project_root(root))
        .or_else(|| {
            let exe = env::current_exe().ok()?;
            find_project_root(exe.parent()?)
        })
        .or_else(|| find_project_root(&env::current_dir().ok()?))
        .and_then(|root| root.canonicalize().ok())
        .map(strip_verbatim_prefix)
}

fn reserve_port() -> io::Result<TcpListener> {
    TcpListener::bind((Ipv4Addr::LOCALHOST, 0))
}

fn is_http_ok(status_line: &str) -> bool {
    let mut parts = status_line.split_ascii_whitespace();
    matches!(parts.next(), Some("HTTP/1.0" | "HTTP/1.1")) && parts.next() == Some("200")
}

fn check_health(address: SocketAddr, timeout: Duration) -> io::Result<bool> {
    let mut stream = TcpStream::connect_timeout(&address, timeout)?;
    stream.set_read_timeout(Some(timeout))?;
    stream.set_write_timeout(Some(timeout))?;
    write!(
        stream,
        "GET /api/health HTTP/1.1\r\nHost: {address}\r\nConnection: close\r\n\r\n"
    )?;
    let mut status_line = String::new();
    BufReader::new(stream.take(512)).read_line(&mut status_line)?;
    Ok(status_line.ends_with('\n') && is_http_ok(&status_line))
}

fn create_process_job() -> io::Result<OwnedHandle> {
    // Al cerrar el Job Object también terminan los descendientes del proceso.
    // SAFETY: el trabajo es anónimo y el handle válido pasa a tener un único propietario.
    let job = unsafe {
        let handle = CreateJobObjectW(ptr::null(), ptr::null());
        if handle.is_null() {
            return Err(io::Error::last_os_error());
        }
        OwnedHandle::from_raw_handle(handle)
    };
    let mut limits = JOBOBJECT_EXTENDED_LIMIT_INFORMATION::default();
    limits.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
    // SAFETY: el handle sigue abierto y el puntero tiene el tipo y el tamaño esperados.
    let result = unsafe {
        SetInformationJobObject(
            job.as_raw_handle(),
            JobObjectExtendedLimitInformation,
            ptr::from_ref(&limits).cast(),
            std::mem::size_of_val(&limits) as u32,
        )
    };
    if result == 0 {
        return Err(io::Error::last_os_error());
    }
    Ok(job)
}

fn spawn_in_job(command: &mut Command, job: &OwnedHandle) -> io::Result<Child> {
    let mut child = command.creation_flags(CREATE_NO_WINDOW).spawn()?;
    // SAFETY: ambos handles permanecen abiertos durante la llamada.
    if unsafe { AssignProcessToJobObject(job.as_raw_handle(), child.as_raw_handle()) } == 0 {
        let error = io::Error::last_os_error();
        // Una consulta breve como nvidia-smi puede haber salido antes de la asignación.
        if child.try_wait().ok().flatten().is_none() {
            let _ = child.kill();
            let _ = child.wait();
            return Err(error);
        }
    }
    Ok(child)
}

struct Backend {
    child: Child,
    job: Option<OwnedHandle>,
    address: SocketAddr,
}

impl Backend {
    fn start(root: &Path) -> Result<Self, String> {
        Self::spawn(root, false)
    }

    fn spawn(root: &Path, capture_output: bool) -> Result<Self, String> {
        let job = create_process_job()
            .map_err(|error| format!("No se pudo preparar el servidor de Scribu: {error}"))?;
        let listener = reserve_port()
            .map_err(|error| format!("No se pudo reservar un puerto local: {error}"))?;
        let address = listener
            .local_addr()
            .map_err(|error| format!("No se pudo obtener el puerto local: {error}"))?;
        let mut command = Command::new(root.join(PYTHON));
        command
            .args(["-m", "scribu.web", "--host", "127.0.0.1", "--port"])
            .arg(address.port().to_string())
            .arg("--no-open")
            .env("SCRIBU_ROOT", root)
            .env("PYTHONPATH", root.join("src"))
            .env("PYTHONUTF8", "1")
            .current_dir(root);
        if capture_output {
            command.stdout(Stdio::piped()).stderr(Stdio::piped());
        }
        drop(listener);
        let child = spawn_in_job(&mut command, &job)
            .map_err(|error| format!("No se pudo iniciar Python en {}: {error}", root.display()))?;
        Ok(Self {
            child,
            job: Some(job),
            address,
        })
    }

    fn ensure_running(&mut self) -> Result<(), String> {
        match self.child.try_wait() {
            Ok(None) => Ok(()),
            Ok(Some(status)) => Err(format!(
                "El servidor de Scribu se cerró al iniciar ({status})."
            )),
            Err(error) => Err(format!(
                "No se pudo comprobar el proceso de Python: {error}"
            )),
        }
    }

    fn wait_until_ready(&mut self) -> Result<(), String> {
        self.wait_until_ready_or_cancelled(&AtomicBool::new(false))
    }

    fn wait_until_ready_or_cancelled(&mut self, closing: &AtomicBool) -> Result<(), String> {
        let deadline = Instant::now() + STARTUP_TIMEOUT;
        loop {
            if closing.load(Ordering::Acquire) {
                return Err("Se cerró la ventana de Scribu.".into());
            }
            self.ensure_running()?;
            let remaining = deadline.saturating_duration_since(Instant::now());
            if remaining.is_zero() {
                return Err(format!(
                    "El servidor de Scribu no respondió en {} segundos.",
                    STARTUP_TIMEOUT.as_secs()
                ));
            }
            if check_health(self.address, HEALTH_INTERVAL.min(remaining)).unwrap_or(false) {
                return self.ensure_running();
            }
            thread::sleep(HEALTH_INTERVAL.min(deadline.saturating_duration_since(Instant::now())));
        }
    }
}

impl Drop for Backend {
    fn drop(&mut self) {
        drop(self.job.take());
        let _ = self.child.kill();
        let _ = self.child.wait();
    }
}

fn json_escape(value: &str) -> String {
    let mut escaped = String::new();
    for character in value.chars() {
        match character {
            '"' => escaped.push_str("\\\""),
            '\\' => escaped.push_str("\\\\"),
            '\n' => escaped.push_str("\\n"),
            '\r' => escaped.push_str("\\r"),
            '\t' => escaped.push_str("\\t"),
            '\0'..='\u{1f}' | '\u{2028}' | '\u{2029}' => {
                use std::fmt::Write as _;
                let _ = write!(escaped, "\\u{:04x}", character as u32);
            }
            _ => escaped.push(character),
        }
    }
    escaped
}

fn js_string_literal(value: &str) -> String {
    format!("\"{}\"", json_escape(value))
}

struct BootstrapProgress {
    stage: &'static str,
    percent: u8,
    log: String,
    log_lines: usize,
}

impl BootstrapProgress {
    fn to_json(&self) -> String {
        format!(
            r#"{{"stage":{},"percent":{},"log":{},"logLines":{},"isError":{}}}"#,
            js_string_literal(self.stage),
            self.percent,
            js_string_literal(&self.log),
            self.log_lines,
            self.stage == "error"
        )
    }
}

struct SetupState {
    root: PathBuf,
    running: AtomicBool,
    closing: AtomicBool,
    backend: Mutex<Option<Backend>>,
    job: Mutex<Option<OwnedHandle>>,
    progress: Mutex<BootstrapProgress>,
}

impl SetupState {
    fn set_stage(&self, stage: &'static str, percent: u8) {
        let mut progress = self.progress.lock().unwrap();
        progress.stage = stage;
        progress.percent = percent;
    }

    fn log_line(&self, window: &WebviewWindow, line: &str) {
        let line_number = {
            let mut progress = self.progress.lock().unwrap();
            progress.log.push_str(line);
            progress.log.push('\n');
            progress.log_lines += 1;
            progress.log_lines
        };
        // El sondeo recupera las líneas emitidas antes de que el HTML esté listo.
        let _ = window.eval(format!(
            "window.appendSetupLog?.({line_number}, {})",
            js_string_literal(line)
        ));
    }

    fn close(&self) {
        self.closing.store(true, Ordering::Release);
        drop(self.job.lock().unwrap().take());
        drop(self.backend.lock().unwrap().take());
    }
}

#[tauri::command]
fn setup_status(app: AppHandle) -> String {
    app.state::<SetupState>().progress.lock().unwrap().to_json()
}

#[tauri::command]
fn retry_setup(app: AppHandle) -> String {
    start_setup(&app, true);
    setup_status(app)
}

fn stream_setup_output(reader: impl Read, mut on_line: impl FnMut(&str)) -> io::Result<()> {
    let mut reader = BufReader::new(reader);
    let mut line = Vec::new();
    while reader.read_until(b'\n', &mut line)? != 0 {
        on_line(String::from_utf8_lossy(&line).trim_end_matches(['\r', '\n']));
        line.clear();
    }
    Ok(())
}

fn run_setup_command(
    state: &SetupState,
    window: &WebviewWindow,
    command: &mut Command,
    mut on_stdout: impl FnMut(&str),
) -> io::Result<ExitStatus> {
    command
        .current_dir(&state.root)
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped());
    let mut child = {
        let job = state.job.lock().unwrap();
        let job = job.as_ref().ok_or_else(|| {
            io::Error::new(io::ErrorKind::Interrupted, "Se cerró la ventana de Scribu.")
        })?;
        spawn_in_job(command, job)?
    };
    let stdout = child.stdout.take().unwrap();
    let stderr = child.stderr.take().unwrap();
    thread::scope(|scope| {
        let stderr =
            scope.spawn(|| stream_setup_output(stderr, |line| state.log_line(window, line)));
        let stdout = stream_setup_output(stdout, |line| {
            state.log_line(window, line);
            on_stdout(line);
        });
        let status = child.wait();
        stderr.join().unwrap()?;
        stdout?;
        status
    })
}

fn run_uv(state: &SetupState, window: &WebviewWindow, args: &[&str]) -> Result<(), String> {
    let root = &state.root;
    let temporary = root.join("data/cache/uv/tmp");
    fs::create_dir_all(&temporary).map_err(|error| format!("{}: {error}", temporary.display()))?;
    let mut command = Command::new(root.join(UV_EXE));
    command
        .args(args)
        .env("UV_CACHE_DIR", root.join("data/cache/uv"))
        .env("UV_PYTHON_INSTALL_DIR", root.join("data/python"))
        .env("UV_PYTHON_PREFERENCE", "only-managed")
        .env("UV_NO_PROGRESS", "1")
        .env("UV_NO_CONFIG", "1")
        .env("UV_STATE_DIR", root.join("data/cache/uv/state"))
        .env("TEMP", &temporary)
        .env("TMP", &temporary)
        .env_remove("UV_TARGET")
        .env_remove("UV_PREFIX");
    let description = format!("uv {}", args.join(" "));
    state.log_line(window, &description);
    let status = run_setup_command(state, window, &mut command, |_| {})
        .map_err(|error| format!("{description}: {error}"))?;
    if !status.success() {
        return Err(format!("{description}: {status}"));
    }
    Ok(())
}

fn install_engine(state: &SetupState, window: &WebviewWindow) -> Result<(), String> {
    let root = &state.root;
    if let Err(error) = fs::remove_file(root.join(READY_MARKER)) {
        if error.kind() != io::ErrorKind::NotFound {
            return Err(format!("{READY_MARKER}: {error}"));
        }
    }

    let mut has_gpu_name = false;
    let gpu_result = run_setup_command(
        state,
        window,
        Command::new("nvidia-smi").args(["--query-gpu=name", "--format=csv,noheader"]),
        |line| has_gpu_name |= !line.trim().is_empty(),
    );
    let has_cuda = gpu_result.is_ok_and(|status| status.success()) && has_gpu_name;
    if !has_cuda {
        state.log_line(window, "NVIDIA CUDA unavailable; using CPU.");
    }

    state.set_stage("python", 20);
    // UV_PYTHON_PREFERENCE=only-managed sustituye a --managed-python:
    // uv rechaza la combinación de la variable y la opción.
    run_uv(
        state,
        window,
        &["venv", "--python", "3.11", "--allow-existing", ".envs/asr"],
    )?;
    // uv usa Scripts\python.exe; el proxy conserva la ruta de Scribu sin cambiar
    // sys.executable ni sys.prefix del intérprete real del entorno virtual.
    env::current_exe()
        .and_then(|exe| fs::copy(exe, root.join(PYTHON)))
        .map_err(|error| format!("{PYTHON}: {error}"))?;

    state.set_stage("torch", 45);
    let (torch, torchaudio, index) = if has_cuda {
        (
            "torch==2.8.0+cu128",
            "torchaudio==2.8.0+cu128",
            "https://download.pytorch.org/whl/cu128",
        )
    } else {
        (
            "torch==2.8.0",
            "torchaudio==2.8.0",
            "https://download.pytorch.org/whl/cpu",
        )
    };
    run_uv(
        state,
        window,
        &[
            "pip",
            "install",
            "--python",
            PYTHON,
            torch,
            torchaudio,
            "--index-url",
            index,
        ],
    )?;

    state.set_stage("deps", 75);
    run_uv(
        state,
        window,
        &["pip", "install", "--python", PYTHON, "-r", REQUIREMENTS],
    )?;

    state.set_stage("cleanup", 92);
    let _ = fs::remove_dir_all(root.join("data/cache/uv"));
    fs::write(root.join(READY_MARKER), "ok\n").map_err(|error| format!("{READY_MARKER}: {error}"))
}

fn capture_backend_output(
    output: impl Read + Send + 'static,
    app: AppHandle,
    window: WebviewWindow,
) -> thread::JoinHandle<()> {
    thread::spawn(move || {
        let state = app.state::<SetupState>();
        let _ = stream_setup_output(output, |line| {
            // Sigue drenando las tuberías tras la navegación para no bloquear el servidor.
            if state.running.load(Ordering::Acquire) {
                state.log_line(&window, line);
            }
        });
    })
}

fn bootstrap(app: &AppHandle, window: &WebviewWindow) -> Result<(), String> {
    let state = app.state::<SetupState>();
    let root = &state.root;
    if needs_bootstrap(root) {
        let data = root.join("data");
        // Impide que dos instancias escriban a la vez en el mismo entorno.
        fs::create_dir_all(&data).map_err(|error| format!("{}: {error}", data.display()))?;
        let _install_lock = OpenOptions::new()
            .write(true)
            .create(true)
            .truncate(false)
            .share_mode(0)
            .open(data.join(".scribu-setup.lock"))
            .map_err(|error| format!("data/.scribu-setup.lock: {error}"))?;
        if needs_bootstrap(root) {
            let job = create_process_job().map_err(|error| format!("Job Object: {error}"))?;
            {
                let mut slot = state.job.lock().unwrap();
                if state.closing.load(Ordering::Acquire) {
                    return Ok(());
                }
                *slot = Some(job);
            }
            let result = install_engine(&state, window);
            drop(state.job.lock().unwrap().take());
            result?;
        }
    }

    state.set_stage("starting", 96);
    if state.closing.load(Ordering::Acquire) {
        return Ok(());
    }
    let mut backend = Backend::spawn(root, true)?;
    let readers = [
        capture_backend_output(
            backend.child.stdout.take().unwrap(),
            app.clone(),
            window.clone(),
        ),
        capture_backend_output(
            backend.child.stderr.take().unwrap(),
            app.clone(),
            window.clone(),
        ),
    ];
    if let Err(error) = backend.wait_until_ready_or_cancelled(&state.closing) {
        drop(backend);
        for reader in readers {
            let _ = reader.join();
        }
        return Err(error);
    }
    let url = backend_url(&backend)?;
    {
        let mut slot = state.backend.lock().unwrap();
        if state.closing.load(Ordering::Acquire) {
            return Ok(());
        }
        *slot = Some(backend);
    }
    if let Err(error) = window.navigate(url) {
        drop(state.backend.lock().unwrap().take());
        return Err(error.to_string());
    }
    Ok(())
}

fn start_setup(app: &AppHandle, retry: bool) {
    let state = app.state::<SetupState>();
    let Some(window) = app.get_webview_window("main") else {
        return;
    };
    {
        let mut progress = state.progress.lock().unwrap();
        if (retry && progress.stage != "error")
            || state.closing.load(Ordering::Acquire)
            || state.running.swap(true, Ordering::AcqRel)
        {
            return;
        }
        (progress.stage, progress.percent) = if needs_bootstrap(&state.root) {
            ("gpu", 8)
        } else {
            ("starting", 96)
        };
    }

    let app = app.clone();
    thread::spawn(move || {
        let state = app.state::<SetupState>();
        if let Err(error) = bootstrap(&app, &window) {
            state.log_line(&window, &error);
            let mut progress = state.progress.lock().unwrap();
            progress.stage = "error";
            state.running.store(false, Ordering::Release);
        } else {
            state.running.store(false, Ordering::Release);
        }
    });
}

fn backend_url(backend: &Backend) -> Result<Url, String> {
    Url::parse(&format!("http://{}/", backend.address))
        .map_err(|error| format!("URL local de Scribu inválida: {error}"))
}

fn show_error(message: &str) {
    let message: Vec<u16> = message.encode_utf16().chain([0]).collect();
    let title: Vec<u16> = "Scribu".encode_utf16().chain([0]).collect();
    // SAFETY: ambos punteros se refieren a cadenas UTF-16 terminadas en nulo.
    unsafe {
        MessageBoxW(
            ptr::null_mut(),
            message.as_ptr(),
            title.as_ptr(),
            MB_OK | MB_ICONERROR,
        );
    }
}

fn run() -> Result<(), String> {
    let root = resolve_project_root().ok_or_else(|| {
        format!("No se encontró Scribu. Define SCRIBU_ROOT con la ruta a la carpeta que contiene {WEB_MODULE} y {PYTHON} o {UV_EXE}.")
    })?;
    let setup_required = needs_bootstrap(&root);
    let (backend, url) = if setup_required {
        (None, None)
    } else {
        let mut backend = Backend::start(&root)?;
        backend.wait_until_ready()?;
        let url = backend_url(&backend)?;
        (Some(backend), Some(url))
    };

    let app = tauri::Builder::default()
        .manage(SetupState {
            root,
            running: AtomicBool::new(false),
            closing: AtomicBool::new(false),
            backend: Mutex::new(backend),
            job: Mutex::new(None),
            progress: Mutex::new(BootstrapProgress {
                stage: if setup_required { "gpu" } else { "splash" },
                percent: if setup_required { 8 } else { 0 },
                log: String::new(),
                log_lines: 0,
            }),
        })
        .invoke_handler(tauri::generate_handler![setup_status, retry_setup])
        .setup(move |app| {
            let window = app
                .get_webview_window("main")
                .ok_or(tauri::Error::WindowNotFound)?;
            match url {
                Some(url) => {
                    window.navigate(url)?;
                    window.show()?;
                }
                None => {
                    window.show()?;
                    start_setup(app.handle(), false);
                }
            }
            Ok(())
        })
        .build(tauri::generate_context!())
        .map_err(|error| format!("No se pudo iniciar la ventana de Scribu: {error}"))?;
    app.run(|app, event| match event {
        RunEvent::WindowEvent {
            label,
            event: WindowEvent::Destroyed,
            ..
        } if label == "main" => {
            app.state::<SetupState>().close();
        }
        RunEvent::Exit => app.state::<SetupState>().close(),
        _ => {}
    });
    Ok(())
}

fn run_python_proxy() -> Option<io::Result<ExitStatus>> {
    let exe = env::current_exe().ok()?;
    if exe.file_name()? != "python.exe" || !exe.parent()?.ends_with(Path::new(".envs").join("asr"))
    {
        return None;
    }
    Some(
        Command::new(exe.with_file_name("Scripts").join("python.exe"))
            .args(env::args_os().skip(1))
            .creation_flags(CREATE_NO_WINDOW)
            .status(),
    )
}

fn main() -> ExitCode {
    if let Some(result) = run_python_proxy() {
        match result {
            Ok(status) => std::process::exit(status.code().unwrap_or(1)),
            Err(error) => {
                eprintln!("Scripts/python.exe: {error}");
                return ExitCode::FAILURE;
            }
        }
    }
    match run() {
        Ok(()) => ExitCode::SUCCESS,
        Err(error) => {
            show_error(&error);
            ExitCode::FAILURE
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::time::{SystemTime, UNIX_EPOCH};

    #[test]
    fn needs_bootstrap_until_installed_but_skips_development() {
        struct TestRoot(PathBuf);
        impl Drop for TestRoot {
            fn drop(&mut self) {
                let _ = fs::remove_dir_all(&self.0);
            }
        }

        let timestamp = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();
        let root = env::temp_dir().join(format!(
            "scribu-bootstrap-{}-{timestamp}",
            std::process::id()
        ));
        fs::create_dir(&root).unwrap();
        let root = TestRoot(root);
        for directory in ["bin", ".envs/asr", "src/scribu"] {
            fs::create_dir_all(root.0.join(directory)).unwrap();
        }
        fs::write(root.0.join(WEB_MODULE), "").unwrap();
        fs::write(root.0.join(UV_EXE), "").unwrap();
        assert!(is_project_root(&root.0));
        assert!(needs_bootstrap(&root.0));

        fs::write(root.0.join(PYTHON), "").unwrap();
        assert!(needs_bootstrap(&root.0));

        fs::write(root.0.join(READY_MARKER), "ok\n").unwrap();
        assert!(!needs_bootstrap(&root.0));
        fs::remove_file(root.0.join(PYTHON)).unwrap();
        assert!(needs_bootstrap(&root.0));

        fs::write(root.0.join(PYTHON), "").unwrap();
        fs::remove_file(root.0.join(READY_MARKER)).unwrap();
        fs::remove_file(root.0.join(UV_EXE)).unwrap();
        assert!(is_project_root(&root.0));
        assert!(!needs_bootstrap(&root.0));
    }

    #[test]
    fn strips_verbatim_windows_paths() {
        for (input, expected) in [
            (r"\\?\C:\Scribu", r"C:\Scribu"),
            (r"C:\Scribu", r"C:\Scribu"),
            (r"\\?\UNC\server\share\Scribu", r"\\server\share\Scribu"),
        ] {
            assert_eq!(strip_verbatim_prefix(input.into()), PathBuf::from(expected));
        }
    }

    #[test]
    fn escapes_setup_status_and_javascript_strings() {
        let progress = BootstrapProgress {
            stage: "error",
            percent: 45,
            log: "\"C:\\Temp\\Scribu\"\r\nnext\u{2028}\t\0".into(),
            log_lines: 2,
        };
        assert_eq!(
            progress.to_json(),
            r#"{"stage":"error","percent":45,"log":"\"C:\\Temp\\Scribu\"\r\nnext\u2028\t\u0000","logLines":2,"isError":true}"#
        );
        assert_eq!(
            js_string_literal("\"); alert(1); //"),
            r#""\"); alert(1); //""#
        );
    }

    #[test]
    fn resolves_project_root_from_executable_ancestors() {
        let manifest_dir = Path::new(env!("CARGO_MANIFEST_DIR"));
        let root = manifest_dir.parent().unwrap().parent().unwrap();
        assert_eq!(find_project_root(manifest_dir), Some(root.to_path_buf()));
        assert!(is_project_root(&resolve_project_root().unwrap()));
        assert_eq!(find_project_root(root.parent().unwrap()), None);
    }

    #[test]
    fn reserves_a_loopback_port() {
        let listener = reserve_port().unwrap();
        let address = listener.local_addr().unwrap();
        assert_eq!(address.ip(), Ipv4Addr::LOCALHOST);
        assert_ne!(address.port(), 0);
        assert!(TcpListener::bind(address).is_err());
    }

    #[test]
    fn recognizes_http_200_only() {
        assert!(is_http_ok("HTTP/1.0 200 OK\r\n"));
        assert!(is_http_ok("HTTP/1.1 200 OK\r\n"));
        assert!(!is_http_ok("HTTP/1.1 404 Not Found\r\n"));
        assert!(!is_http_ok("HTTP/1.1 2000 OK\r\n"));
        assert!(!is_http_ok("not HTTP/1.1 200 OK\r\n"));
    }

    #[test]
    fn starts_and_stops_the_python_backend_without_a_window() {
        let root = resolve_project_root().unwrap();
        let mut backend = Backend::start(&root).unwrap();
        backend.wait_until_ready().unwrap();
        let address = backend.address;
        drop(backend);
        assert!(TcpStream::connect_timeout(&address, HEALTH_INTERVAL).is_err());
    }
}
