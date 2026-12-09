"use strict";

const I18N = {
  es: {
    pageTitle: "Scribu · Editor de transcripciones",
    sessions: "Sesiones",
    newRun: "Nueva transcripción",
    sidebarDrop: "Arrastra un audio o vídeo aquí",
    switchLanguage: "Cambiar a inglés",
    openGithub: "Abrir repositorio en GitHub",
    updateTitle: "Nueva actualización disponible",
    updateBadge: (latest) => `↑ Nueva actualización (v${latest})`,
    updateMessage: (latest, current) => `Scribu v${latest} está disponible (tienes v${current}). ¿Quieres abrir GitHub para descargarla? Tus modelos y transcripciones se conservarán.`,
    updateLater: "Más tarde",
    updateOnGithub: "Actualizar en GitHub",
    deleteSession: "Eliminar sesión",
    deleteWarning: (title) => `¿Eliminar definitivamente «${title}»? Se borrarán la transcripción y el audio de esta sesión.`,
    deletePermanently: "Eliminar definitivamente",
    sessionDeleted: "Sesión eliminada",
    copy: "Copiar",
    copied: "Copiado",
    copyFailed: "No se pudo copiar el texto.",
    fetchTextFailed: "No se pudo obtener el texto de la transcripción.",
    downloads: "Descargas",
    export: "Exportar",
    exportFormat: (format) => `Exportar ${format}`,
    exported: (name) => `Exportado: ${name}`,
    exportFailed: "No se pudo exportar el archivo.",
    original: "Original",
    downloadOriginal: "Descargar el archivo original",
    searchTranscript: "Buscar en la transcripción",
    searchPlaceholder: "Buscar texto…",
    searchText: "Buscar texto",
    previousMatch: "Coincidencia anterior",
    nextMatch: "Coincidencia siguiente",
    filterSegments: "Filtrar intervenciones",
    timestamps: "Timestamps",
    all: "Todos",
    review: "Revisar",
    reviewFilter: (count) => `Revisar (${count})`,
    retry: "Reintentar",
    emptyTitle: "Transcribe tu primer audio",
    emptyHint: "Arrastra aquí un archivo de audio o vídeo para empezar.",
    chooseFile: "Elegir archivo",
    transcript: "Transcripción",
    loadingRuns: "Cargando ejecuciones…",
    selectRunHint: "Selecciona una ejecución o inicia una nueva transcripción.",
    player: "Reproductor",
    back: "Retroceder cinco segundos",
    backTitle: "Retroceder cinco segundos (←)",
    play: "Reproducir",
    pause: "Pausar",
    playTitle: "Reproducir o pausar (Espacio)",
    forward: "Avanzar cinco segundos",
    forwardTitle: "Avanzar cinco segundos (→)",
    playbackPosition: "Posición de reproducción",
    speed: "Velocidad",
    playbackSpeed: "Velocidad de reproducción",
    autoScroll: "Auto-scroll",
    volume: "Volumen",
    waveformUnavailable: "Forma de onda no disponible",
    noAudio: "Sin audio",
    audioUnavailable: "El archivo de audio de esta ejecución no está disponible.",
    playbackFailed: (error) => `No se pudo reproducir el audio: ${error}`,
    localProcessing: "Procesamiento local",
    close: "Cerrar",
    chooseMedia: "Elegir audio o vídeo",
    fileHint: "Haz clic o arrastra un archivo",
    language: "Idioma",
    detectLanguage: "Detectar automáticamente",
    langEs: "Español",
    langEn: "Inglés",
    langFr: "Francés",
    langDe: "Alemán",
    langIt: "Italiano",
    langPt: "Portugués",
    langNl: "Neerlandés",
    langPl: "Polaco",
    langEl: "Griego",
    langAr: "Árabe",
    langZh: "Chino",
    langJa: "Japonés",
    langKo: "Coreano",
    langVi: "Vietnamita",
    speakers: "Oradores",
    speakerCount: (count) => count === 1 ? "voz" : "voces",
    segmentCount: (count) => count === 1 ? "intervención" : "intervenciones",
    chunkCount: (count) => count === 1 ? "bloque" : "bloques",
    wordCount: (count) => count === 1 ? "palabra" : "palabras",
    speakerName: (name) => `Nombre de ${name}`,
    speakerAt: (time) => `Hablante en ${time}`,
    uncertain: "Dudoso",
    unassigned: "Sin asignar",
    automatic: "Automático",
    noDiarization: "Sin diarización",
    model: "Modelo",
    modelQ8: "Recomendado (Cohere 2 Q8 · 2,2 GB)",
    modelBF16: "Máxima precisión (Cohere 2 BF16 · 4,0 GB)",
    modelNano: "Ligero (Cohere 2 Nano · 0,5 GB)",
    advanced: "Opciones avanzadas",
    sessionName: "Nombre de sesión (opcional)",
    sessionExample: "Ej. Entrevista Kojima",
    trimStart: "Inicio (hh:mm:ss)",
    trimEnd: "Fin (hh:mm:ss)",
    trimHint: "Vacíos = audio completo. También se admite mm:ss o segundos.",
    keepDisfluencies: "Conservar muletillas / disfluencias",
    enhanceAudio: "Mejorar audio (micro ruidoso)",
    diarizer: "Motor de diarización",
    diarizerNemotron: "Nemotron 3 (recomendado · 0,1 GB)",
    diarizerExclusive: "pyannote 4 community-1 (exclusivo)",
    diarizerStandard: "pyannote 4 community-1 (estándar · con solapamientos)",
    diarizerDiariZen: "DiariZen Large V2 (no comercial · opcional)",
    minSpeaker: "Mínimo por voz (s)",
    device: "Dispositivo",
    autoDevice: "Automático (GPU si hay)",
    transcribe: "Transcribir",
    showLog: "Ver registro técnico",
    jobLog: "Registro de la transcripción",
    openResult: "Ver transcripción",
    dropOverlay: "Suelta el audio o vídeo para transcribir",
    invalidMedia: "Elige un archivo de audio o vídeo compatible.",
    missingMedia: "Selecciona un archivo de audio o vídeo.",
    uploading: "Subiendo archivo…",
    record: "Grabar",
    recordResume: "Grabación en curso",
    recordTitle: "Grabar audio",
    recordSource: "Fuente de audio",
    recordSystem: "Audio de Windows (PC)",
    recordBoth: "Audio de Windows + Micrófono",
    recordMic: "Solo micrófono",
    recordOutput: "Salida de Windows",
    recordInput: "Micrófono",
    recordElapsed: "Tiempo de grabación",
    recordLevel: "Nivel de audio",
    recordStart: "Iniciar grabación",
    recordStop: "Detener y transcribir",
    recordUnavailable: "No hay dispositivos WASAPI disponibles para grabar.",
    recordMissingDevice: "El dispositivo de audio solicitado no está disponible.",
    recordInvalidMode: "Modo de grabación inválido.",
    recordAlreadyActive: "Ya hay una grabación activa.",
    recordNotActive: "No hay una grabación activa.",
    recordFailed: "No se pudo completar la grabación.",
    recordConnection: "No se pudo consultar el estado de la grabación.",
    jobStarting: "Iniciando transcripción…",
    jobAudio: "Preparando audio…",
    jobDiarization: "Identificando voces…",
    jobAnalyzing: "Analizando intervenciones…",
    jobVoices: "Voces identificadas",
    jobAsr: "Cargando Cohere Transcribe 2…",
    jobTranscribing: "Transcribiendo audio…",
    jobDownload: "Descargando modelo…",
    jobDownloadModel: (label, pct) => `Descargando ${label} (${pct} %)…`,
    jobChunk: (chunk) => `Transcribiendo bloque ${chunk}…`,
    jobExport: "Guardando resultados…",
    jobDone: "Transcripción completada",
    jobError: "Error durante la transcripción",
    success: "Transcripción completada · Pulsa Reproducir o haz clic en cualquier palabra para escuchar.",
    discardChanges: "Hay cambios pendientes. ¿Descartarlos y cambiar de sesión?",
    saving: "Guardando…",
    saved: "Guardado",
    segmentText: "Texto de la intervención",
    apply: "Aplicar",
    cancel: "Cancelar",
    emptySegment: "La intervención no puede estar vacía.",
    playSegment: "Reproducir desde esta intervención",
    overlap: "Solapamiento",
    edit: "Editar",
    merge: "Unir",
    mergePrevious: "Unir con la intervención anterior",
    noSegments: "No hay intervenciones para este filtro.",
  },
  en: {
    pageTitle: "Scribu · Transcript editor",
    sessions: "Sessions",
    newRun: "New transcription",
    sidebarDrop: "Drop audio or video here",
    switchLanguage: "Switch to Spanish",
    openGithub: "Open GitHub repository",
    updateTitle: "New update available",
    updateBadge: (latest) => `↑ New update available (v${latest})`,
    updateMessage: (latest, current) => `Scribu v${latest} is available (you are on v${current}). Do you want to open GitHub to download it? Your models and transcripts will be kept.`,
    updateLater: "Later",
    updateOnGithub: "Update on GitHub",
    deleteSession: "Delete session",
    deleteWarning: (title) => `Permanently delete “${title}”? This will remove the transcript and audio for this session.`,
    deletePermanently: "Delete permanently",
    sessionDeleted: "Session deleted",
    copy: "Copy",
    copied: "Copied",
    copyFailed: "Could not copy the text.",
    fetchTextFailed: "Could not get the transcript text.",
    downloads: "Downloads",
    export: "Export",
    exportFormat: (format) => `Export ${format}`,
    exported: (name) => `Exported: ${name}`,
    exportFailed: "Could not export the file.",
    original: "Original",
    downloadOriginal: "Download the original file",
    searchTranscript: "Search the transcript",
    searchPlaceholder: "Search text…",
    searchText: "Search text",
    previousMatch: "Previous match",
    nextMatch: "Next match",
    filterSegments: "Filter segments",
    timestamps: "Timestamps",
    all: "All",
    review: "Review",
    reviewFilter: (count) => `Review (${count})`,
    retry: "Retry",
    emptyTitle: "Transcribe your first audio file",
    emptyHint: "Drop an audio or video file here to get started.",
    chooseFile: "Choose file",
    transcript: "Transcript",
    loadingRuns: "Loading sessions…",
    selectRunHint: "Select a session or start a new transcription.",
    player: "Player",
    back: "Skip back five seconds",
    backTitle: "Skip back five seconds (←)",
    play: "Play",
    pause: "Pause",
    playTitle: "Play or pause (Space)",
    forward: "Skip forward five seconds",
    forwardTitle: "Skip forward five seconds (→)",
    playbackPosition: "Playback position",
    speed: "Speed",
    playbackSpeed: "Playback speed",
    autoScroll: "Auto-scroll",
    volume: "Volume",
    waveformUnavailable: "Waveform unavailable",
    noAudio: "No audio",
    audioUnavailable: "The audio file for this session is unavailable.",
    playbackFailed: (error) => `Could not play audio: ${error}`,
    localProcessing: "Local processing",
    close: "Close",
    chooseMedia: "Choose audio or video",
    fileHint: "Click or drop a file",
    language: "Language",
    detectLanguage: "Detect automatically",
    langEs: "Spanish",
    langEn: "English",
    langFr: "French",
    langDe: "German",
    langIt: "Italian",
    langPt: "Portuguese",
    langNl: "Dutch",
    langPl: "Polish",
    langEl: "Greek",
    langAr: "Arabic",
    langZh: "Chinese",
    langJa: "Japanese",
    langKo: "Korean",
    langVi: "Vietnamese",
    speakers: "Speakers",
    speakerCount: (count) => count === 1 ? "speaker" : "speakers",
    segmentCount: (count) => count === 1 ? "segment" : "segments",
    chunkCount: (count) => count === 1 ? "chunk" : "chunks",
    wordCount: (count) => count === 1 ? "word" : "words",
    speakerName: (name) => `Name for ${name}`,
    speakerAt: (time) => `Speaker at ${time}`,
    uncertain: "Uncertain",
    unassigned: "Unassigned",
    automatic: "Automatic",
    noDiarization: "No speaker diarization",
    model: "Model",
    modelQ8: "Recommended (Cohere 2 Q8 · 2.2 GB)",
    modelBF16: "Highest accuracy (Cohere 2 BF16 · 4.0 GB)",
    modelNano: "Lightweight (Cohere 2 Nano · 0.5 GB)",
    advanced: "Advanced options",
    sessionName: "Session name (optional)",
    sessionExample: "E.g. Kojima interview",
    trimStart: "Start (hh:mm:ss)",
    trimEnd: "End (hh:mm:ss)",
    trimHint: "Leave blank for the full audio. Also accepts mm:ss or seconds.",
    keepDisfluencies: "Keep filler words and disfluencies",
    enhanceAudio: "Enhance audio (noisy mic)",
    diarizer: "Diarization engine",
    diarizerNemotron: "Nemotron 3 (recommended · 0.1 GB)",
    diarizerExclusive: "pyannote 4 community-1 (exclusive)",
    diarizerStandard: "pyannote 4 community-1 (standard · includes overlaps)",
    diarizerDiariZen: "DiariZen Large V2 (non-commercial · optional)",
    minSpeaker: "Minimum per speaker (s)",
    device: "Device",
    autoDevice: "Automatic (GPU if available)",
    transcribe: "Transcribe",
    showLog: "Show technical log",
    jobLog: "Transcription log",
    openResult: "View transcript",
    dropOverlay: "Drop audio or video to transcribe",
    invalidMedia: "Choose a supported audio or video file.",
    missingMedia: "Select an audio or video file.",
    uploading: "Uploading file…",
    record: "Record",
    recordResume: "Recording in progress",
    recordTitle: "Record audio",
    recordSource: "Audio source",
    recordSystem: "Windows audio (PC)",
    recordBoth: "Windows audio + microphone",
    recordMic: "Microphone only",
    recordOutput: "Windows output",
    recordInput: "Microphone",
    recordElapsed: "Recording time",
    recordLevel: "Audio level",
    recordStart: "Start recording",
    recordStop: "Stop and transcribe",
    recordUnavailable: "No WASAPI devices are available for recording.",
    recordMissingDevice: "The requested audio device is unavailable.",
    recordInvalidMode: "Invalid recording mode.",
    recordAlreadyActive: "A recording is already in progress.",
    recordNotActive: "There is no active recording.",
    recordFailed: "Could not complete the recording.",
    recordConnection: "Could not check the recording status.",
    jobStarting: "Starting transcription…",
    jobAudio: "Preparing audio…",
    jobDiarization: "Identifying speakers…",
    jobAnalyzing: "Analyzing speaker turns…",
    jobVoices: "Speakers identified",
    jobAsr: "Loading Cohere Transcribe 2…",
    jobTranscribing: "Transcribing audio…",
    jobDownload: "Downloading model…",
    jobDownloadModel: (label, pct) => `Downloading ${label} (${pct}%)…`,
    jobChunk: (chunk) => `Transcribing chunk ${chunk}…`,
    jobExport: "Saving results…",
    jobDone: "Transcription complete",
    jobError: "Transcription failed",
    success: "Transcription complete · Press Play or click any word to listen.",
    discardChanges: "There are unsaved changes. Discard them and switch sessions?",
    saving: "Saving…",
    saved: "Saved",
    segmentText: "Segment text",
    apply: "Apply",
    cancel: "Cancel",
    emptySegment: "The segment cannot be empty.",
    playSegment: "Play from this segment",
    overlap: "Overlap",
    edit: "Edit",
    merge: "Merge",
    mergePrevious: "Merge with the previous segment",
    noSegments: "No segments match this filter.",
  },
};

function chooseUiLanguage(preferred, system) {
  if (preferred === "es" || preferred === "en") return preferred;
  return system.toLowerCase().startsWith("es") ? "es" : "en";
}

function chooseAsrLanguage(preferred, system, options) {
  if (options.includes(preferred)) return preferred;
  const base = system.toLowerCase().split("-")[0];
  return options.includes(base) ? base : "auto";
}

const systemLanguage = navigator.language || navigator.languages?.[0] || "";
let uiLanguage = chooseUiLanguage(localStorage.getItem("scribu-ui-lang"), systemLanguage);
let numeric = new Intl.NumberFormat(uiLanguage, {useGrouping: "always"});

function t(key, ...args) {
  const message = I18N[uiLanguage][key];
  return typeof message === "function" ? message(...args) : message;
}

const translationTargets = {
  "data-i18n": null,
  "data-i18n-placeholder": "placeholder",
  "data-i18n-title": "title",
  "data-i18n-aria": "aria-label",
};
const translationSelector = Object.keys(translationTargets).map((marker) => `[${marker}]`).join(", ");
const translationArgs = new WeakMap();

function translate(element) {
  for (const [marker, attribute] of Object.entries(translationTargets)) {
    const key = element.getAttribute(marker);
    if (!key) continue;
    const text = t(key, ...(translationArgs.get(element)?.[marker] ?? []));
    if (attribute) element.setAttribute(attribute, text);
    else if (element.textContent !== text) element.textContent = text;
  }
}

function localize(element, key, marker = "data-i18n", ...args) {
  element.setAttribute(marker, key);
  if (args.length) translationArgs.set(element, {...translationArgs.get(element), [marker]: args});
  translate(element);
  return element;
}

const $ = (id) => document.getElementById(id);
const audio = $("audio");
const transcript = $("transcript");
const deleteDialog = $("delete-dialog");
const confirmDelete = $("confirm-delete");
const sourceTitle = $("source-name");
const waveform = $("waveform");
const waveContext = waveform.getContext("2d");
const waveLayer = document.createElement("canvas");
const waveLayerContext = waveLayer.getContext("2d");
const svgNS = "http://www.w3.org/2000/svg";
const voiceColorCount = 6;
const specialSpeakers = new Map([
  ["status:DUDOSO", "uncertain"],
  ["status:SIN_ASIGNAR", "unassigned"],
]);
const drafts = new Map();
const saveQueue = [];
let runs = [];
let current;
let deleteTarget;
let sourceTitleText = "";
let filter = "all";
let names = new Map();
let voices = new Map();
let wordsBySegment = [];
let visible = [];
let activeSegment;
let activeWord;
let frame = 0;
let editForm;
let saveTask;
let saveError;
let renameTimer;
let selectionRequest = 0;
let scrollingPausedUntil = 0;
let automaticScrollUntil = 0;
let scrollPending = false;
let resultId;
let selectedMedia;
let dragDepth = 0;
let copyTimer;
let statusMessage;
let statusTimer;
let jobStatusMessage;
let searchMatches = [];
let searchIndex = -1;
let waveRequest;
let waveData;
let waveWidth = 0;
let waveHeight = 0;
let waveBars;
let wavePalette;
let waveDuration = 0;
let waveHover;
let wavePointer;

function node(tag, className, text) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (text !== undefined) element.textContent = text;
  return element;
}

function button(text, className) {
  const element = node("button", className, text);
  element.type = "button";
  return element;
}

function icon(name, element = document.createElementNS(svgNS, "svg")) {
  element.setAttribute("class", "icon");
  element.setAttribute("aria-hidden", "true");
  const use = document.createElementNS(svgNS, "use");
  use.setAttribute("href", `#icon-${name}`);
  element.replaceChildren(use);
  return element;
}

async function api(url, options) {
  const response = await fetch(url, options);
  const data = await response.json();
  if (!response.ok) {
    const error = new Error(data.error || `Error HTTP ${response.status}`);
    error.code = data.code;
    throw error;
  }
  return data;
}

function post(url, data) {
  return api(url, {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify(data),
  });
}

function runUrl(id = current.id) {
  return `/api/runs/${encodeURIComponent(id)}`;
}

function renderStatus() {
  $("status").textContent = typeof statusMessage === "function" ? statusMessage() : statusMessage ?? "";
}

function setStatus(message = "", error = false, success = false) {
  clearTimeout(statusTimer);
  statusMessage = message;
  renderStatus();
  $("status").classList.toggle("status-success", success);
  $("status-bar").hidden = !message;
  $("status-bar").toggleAttribute("data-error", error);
  $("retry-save").hidden = !saveError;
  if (success) statusTimer = setTimeout(() => setStatus(), 5000);
}

function timestamp(seconds) {
  const tenths = Math.floor((Number.isFinite(seconds) ? Math.max(0, seconds) : 0) * 10);
  const minutes = String(Math.floor(tenths / 600)).padStart(2, "0");
  return `${minutes}:${String(Math.floor(tenths / 10) % 60).padStart(2, "0")}.${tenths % 10}`;
}

function sourceName(source) {
  return source.split(/[\\/]/).pop();
}

function setSourceTitle(text) {
  sourceTitleText = text;
  sourceTitle.title = text;
  sourceTitle.dataset.marquee = "0";
  sourceTitle.style.removeProperty("--marquee-duration");
  sourceTitle.replaceChildren(node("span", "title-copy", sourceTitleText));
  updateTitleMarquee();
}

function updateTitleMarquee() {
  const copy = sourceTitle.querySelector(".title-copy");
  if (!copy || !sourceTitle.clientWidth) return;

  const {paddingLeft, paddingRight} = getComputedStyle(sourceTitle);
  const availableWidth = sourceTitle.clientWidth - parseFloat(paddingLeft) - parseFloat(paddingRight);
  const copyWidth = copy.getBoundingClientRect().width;
  if (copyWidth <= availableWidth) {
    if (sourceTitle.dataset.marquee === "1") {
      sourceTitle.replaceChildren(copy);
      sourceTitle.dataset.marquee = "0";
      sourceTitle.style.removeProperty("--marquee-duration");
    }
    return;
  }

  sourceTitle.style.setProperty("--marquee-duration", `${Math.max(8, Math.round((copyWidth + 48) / 42))}s`);
  if (sourceTitle.dataset.marquee === "1") return;
  const track = node("span", "title-track");
  const duplicate = node("span", "title-copy", sourceTitleText);
  duplicate.setAttribute("aria-hidden", "true");
  track.append(copy, duplicate);
  sourceTitle.replaceChildren(track);
  sourceTitle.dataset.marquee = "1";
}

function renderRuns() {
  $("runs").replaceChildren(...runs.map((run) => {
    const item = button("", "run");
    const date = new Date(run.modified_at).toLocaleString(uiLanguage === "es" ? "es-ES" : "en-US", {dateStyle: "short", timeStyle: "short"});
    item.title = run.id;
    item.setAttribute("aria-current", String(current?.id === run.id));
    item.append(node("strong", "", run.title || run.source_name), node("small", "", `${timestamp(run.duration_sec)} · ${date}`), icon("wave"));
    item.addEventListener("click", () => selectRun(run.id));
    const remove = button("", "run-delete");
    remove.append(icon("close"));
    remove.setAttribute("aria-haspopup", "dialog");
    localize(remove, "deleteSession", "data-i18n-aria");
    localize(remove, "deleteSession", "data-i18n-title");
    remove.addEventListener("click", () => {
      deleteTarget = run.id;
      localize($("delete-warning"), "deleteWarning", "data-i18n", run.title || run.source_name);
      deleteDialog.showModal();
    });
    const wrapper = node("div", "run-item");
    wrapper.append(item, remove);
    return wrapper;
  }));
}

async function refreshRuns() {
  runs = await api("/api/runs");
  renderRuns();
}

async function selectRun(id) {
  if (confirmDelete.disabled || current?.id === id || (editForm && !editForm.commit())) return false;
  flushNames();
  const request = ++selectionRequest;
  await saveTask;
  if (request !== selectionRequest) return false;
  if ((saveError || renameChangesExist()) && !window.confirm(t("discardChanges"))) {
    return false;
  }
  try {
    const data = await api(runUrl(id));
    if (request !== selectionRequest || saveTask) return false;
    current = data;
    filter = "all";
    $("search-input").value = "";
    searchIndex = -1;
    drafts.clear();
    saveQueue.length = 0;
    saveError = undefined;
    transcript.inert = false;
    clearTimeout(renameTimer);
    editForm?.close(false);
    audio.pause();
    if (data.has_audio) audio.src = data.audio_url;
    else audio.removeAttribute("src");
    audio.load();
    setStatus(data.has_audio ? "" : () => t("audioUnavailable"));
    wordsBySegment = mapWords(data);
    renderSession();
    loadWaveform();
    renderStats();
    updatePlayback();
    renderRuns();
    scrollingPausedUntil = 0;
    automaticScrollUntil = performance.now() + 100;
    transcript.scrollTop = 0;
    return true;
  } catch (error) {
    if (request === selectionRequest) setStatus(error.message);
    return false;
  }
}

deleteDialog.addEventListener("cancel", (event) => {
  if (confirmDelete.disabled) event.preventDefault();
});

confirmDelete.addEventListener("click", async () => {
  const targetId = deleteTarget;
  const deletedIndex = runs.findIndex((run) => run.id === targetId);
  const wasActive = current?.id === targetId;
  confirmDelete.disabled = true;
  $("cancel-delete").disabled = true;
  selectionRequest++;
  let previous;
  let deleted = false;
  try {
    if (wasActive) {
      clearTimeout(renameTimer);
      await saveTask;
      previous = current;
      editForm?.close(false);
      drafts.clear();
      saveQueue.length = 0;
      saveError = undefined;
      current = undefined;
      audio.pause();
      audio.removeAttribute("src");
      audio.load();
      loadWaveform();
      updatePlayback();
    }

    await post(`${runUrl(targetId)}/delete`, {});
    deleted = true;
    if (wasActive) {
      $("speakers").replaceChildren();
      $("session").hidden = true;
      transcript.hidden = true;
      $("empty-view").hidden = false;
    }
    runs = runs.filter((run) => run.id !== targetId);
    await refreshRuns();
  } catch (error) {
    if (deleted) renderRuns();
    else if (previous) {
      current = previous;
      transcript.inert = false;
      if (current.has_audio) {
        audio.src = current.audio_url;
        audio.load();
      }
      renderSession();
      renderStats();
      loadWaveform();
      updatePlayback();
    }
    setStatus(error.message, true);
    return;
  } finally {
    confirmDelete.disabled = false;
    $("cancel-delete").disabled = false;
    deleteDialog.close();
  }

  const neighbor = Math.max(0, Math.min(deletedIndex, runs.length - 1));
  if (wasActive && runs.length) await selectRun(runs[neighbor].id);
  const nextFocus = $("runs").querySelectorAll(".run")[neighbor] ?? $("new-run");
  nextFocus.focus();
  setStatus(() => t("sessionDeleted"), false, true);
});

function speakerKey(segment) {
  return segment.speaker_id == null ? `status:${segment.speaker}` : `id:${segment.speaker_id}`;
}

function displaySpeakerName(name) {
  const match = /^(?:Persona|Speaker)\s+(\d+)$/.exec(String(name ?? "").trim());
  if (!match) return name;
  return uiLanguage === "es" ? `Persona ${match[1]}` : `Speaker ${match[1]}`;
}

function refreshSpeakerLabels() {
  if (!current || current.diarization_enabled === false) return;
  const mapping = pendingNames();
  for (const [id, rawName] of Object.entries(mapping)) {
    names.set(`id:${id}`, displaySpeakerName(rawName));
  }
  for (const input of $("speakers").querySelectorAll("input")) {
    const label = names.get(`id:${input.dataset.speakerId}`);
    if (document.activeElement !== input) input.value = label;
    localize(input, "speakerName", "data-i18n-aria", label);
  }
  for (const option of transcript.querySelectorAll(".segment-speaker option")) {
    if (!specialSpeakers.has(option.value)) option.textContent = names.get(option.value);
  }
  renderFilters();
  renderDownloads();
}

function renderSession() {
  $("session").hidden = false;
  $("empty-view").hidden = true;
  transcript.hidden = false;
  setSourceTitle(current.title || sourceName(current.source));
  const speakers = current.diarization_enabled === false ? [] : Object.entries(current.speaker_names || current.speakers);
  names = new Map([...speakers.map(([id, name]) => [`id:${id}`, displaySpeakerName(name)]), ...specialSpeakers]);
  voices = new Map(speakers.map(([id], index) => [`id:${id}`, index % voiceColorCount]));
  $("speakers").replaceChildren(...speakers.map(([id, name]) => {
    const label = node("label", "speaker-chip");
    label.dataset.voice = voices.get(`id:${id}`);
    const shown = displaySpeakerName(name);
    const input = node("input");
    input.type = "text";
    input.required = true;
    input.value = shown;
    input.dataset.speakerId = id;
    localize(input, "speakerName", "data-i18n-aria", shown);
    label.append(input);
    return label;
  }));
  $("rename").hidden = !speakers.length;
  renderDownloads();
  renderFilters();
  renderSegments();
}

function renderStats() {
  const stats = current.stats;
  const diarized = current.diarization_enabled !== false;
  const segmentLabel = diarized ? "segmentCount" : "chunkCount";
  const duration = playbackDuration() || current.asr?.duration_sec
    || runs.find((run) => run.id === current.id)?.duration_sec || 0;
  const asr = current.asr?.model?.split("/").pop();
  const diar = current.diar?.model?.split("/").pop();
  const asrName = {
    "cohere-transcribe-2.0": "Cohere 2",
    "cohere-transcribe-2.0-nano": "Cohere 2 Nano",
    "cohere-transcribe-2.0-Q8_0": "Cohere 2 Q8",
    "cohere-transcribe-2.0-BF16": "Cohere 2 BF16",
    "cohere-transcribe-2.0-nano-Q8_0": "Cohere 2 Nano",
  }[asr] ?? asr;
  const diarName = {
    "speaker-diarization-community-1": "pyannote 4",
    "Nemotron-3-Diarization-Q8_0": "Nemotron 3",
  }[diar] ?? (diar?.toLowerCase().includes("diarizen") ? "DiariZen V2" : diar ?? current.diar?.engine);
  $("stats").textContent = [
    diarized ? `${numeric.format(stats.speakers)} ${t("speakerCount", stats.speakers)}` : t("noDiarization"),
    timestamp(duration).split(".")[0],
    [asrName, diarized ? diarName : null].filter(Boolean).join(" + "),
  ].filter(Boolean).join(" · ");
  $("stats").title = [
    `${numeric.format(stats.segments)} ${t(segmentLabel, stats.segments)}`,
    `${numeric.format(stats.words)} ${t("wordCount", stats.words)}`,
    diarized ? `${numeric.format(stats.review_words ?? 0)} ${t("review").toLowerCase()}` : null,
  ].filter(Boolean).join(" · ");
}

function renderDownloads() {
  const timestamps = $("include-timestamps").checked ? "1" : "0";
  const review = $("include-review").checked ? "1" : "0";
  transcript.dataset.timestamps = timestamps;
  transcript.dataset.review = review;
  if (!current) return;
  const options = new URLSearchParams({timestamps, review, lang: uiLanguage});
  const srtOptions = new URLSearchParams({lang: uiLanguage});
  $("downloads").replaceChildren(...[
    ["txt", "TXT"], ["srt", "SRT"], ["md", "Markdown"], ["json", "JSON"], ["original", ""],
  ].map(([format, label]) => {
    const link = node("a", "download", label);
    if (format === "original") {
      localize(link, "original");
      localize(link, "downloadOriginal", "data-i18n-title");
    } else {
      localize(link, "exportFormat", "data-i18n-title", label);
    }
    const query = format === "txt" || format === "md" ? `?${options}`
      : format === "srt" ? `?${srtOptions}` : "";
    link.href = `${runUrl()}/download/${format}${query}`;
    link.dataset.format = format;
    link.download = "";
    return link;
  }));
}

$("include-timestamps").addEventListener("change", renderDownloads);
$("include-review").addEventListener("change", renderDownloads);

function exportFileMeta(format) {
  const base = (current?.title || current?.id || "transcripcion")
    .replace(/\.(aac|aiff?|avi|flac|m4[abv]|mkv|mov|mp[34]|mpeg|ogg|opus|wav|webm|wm[av])$/i, "")
    .replace(/[<>:"/\\|?*\x00-\x1f]+/g, "_")
    .replace(/[. ]+$/g, "")
    .trim() || "transcripcion";
  const spec = {
    txt: {suffix: ".txt", ext: ".txt", mime: "text/plain", description: "TXT"},
    srt: {suffix: ".srt", ext: ".srt", mime: "text/plain", description: "SRT"},
    md: {suffix: ".md", ext: ".md", mime: "text/markdown", description: "Markdown"},
    json: {suffix: ".json", ext: ".json", mime: "application/json", description: "JSON"},
    original: {suffix: "_original.txt", ext: ".txt", mime: "text/plain", description: "TXT"},
  }[format] || {suffix: ".txt", ext: ".txt", mime: "text/plain", description: "TXT"};
  return {...spec, suggestedName: `${base}${spec.suffix}`};
}

async function exportTranscript(link) {
  const meta = exportFileMeta(link.dataset.format || "txt");
  let handle = null;
  if (typeof window.showSaveFilePicker === "function") {
    try {
      handle = await window.showSaveFilePicker({
        suggestedName: meta.suggestedName,
        types: [{description: meta.description, accept: {[meta.mime]: [meta.ext]}}],
      });
    } catch (error) {
      if (error?.name === "AbortError") return;
      handle = null;
    }
  }
  try {
    if (saveTask) await saveTask;
    const response = await fetch(link.href, {cache: "no-store"});
    if (!response.ok) {
      const data = await response.json().catch(() => null);
      throw new Error(data?.error || t("exportFailed"));
    }
    const blob = await response.blob();
    if (handle) {
      const writable = await handle.createWritable();
      await writable.write(blob);
      await writable.close();
      const savedName = handle.name || meta.suggestedName;
      setStatus(() => t("exported", savedName), false, true);
      return;
    }
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = meta.suggestedName;
    anchor.style.display = "none";
    document.body.append(anchor);
    anchor.click();
    anchor.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    setStatus(() => t("exported", meta.suggestedName), false, true);
  } catch (error) {
    setStatus(error?.message || t("exportFailed"), true);
  }
}

const exportMenu = $("export-menu");
$("downloads").addEventListener("click", (event) => {
  const link = event.target.closest(".download");
  if (!link) return;
  event.preventDefault();
  exportMenu.open = false;
  exportMenu.querySelector("summary").focus();
  void exportTranscript(link);
});
document.addEventListener("click", (event) => {
  if (exportMenu.open && !exportMenu.contains(event.target)) exportMenu.open = false;
});
document.addEventListener("keydown", (event) => {
  if (event.key !== "Escape" || !exportMenu.open) return;
  exportMenu.open = false;
  exportMenu.querySelector("summary").focus();
});

async function copyToClipboard(text) {
  try {
    await navigator.clipboard.writeText(text);
  } catch {
    const focused = document.activeElement;
    const field = node("textarea", "clipboard-buffer");
    field.value = text;
    field.readOnly = true;
    document.body.append(field);
    field.select();
    try {
      if (!document.execCommand("copy")) throw new Error(t("copyFailed"));
    } finally {
      field.remove();
      focused?.focus({preventScroll: true});
    }
  }
}

$("copy-text").addEventListener("click", async () => {
  const copy = $("copy-text");
  const label = copy.querySelector("span");
  clearTimeout(copyTimer);
  copy.disabled = true;
  try {
    const url = $("downloads").querySelector('[data-format="txt"]').href;
    await saveTask;
    const response = await fetch(url);
    if (!response.ok) throw new Error(t("fetchTextFailed"));
    await copyToClipboard(await response.text());
    localize(label, "copied");
    copyTimer = setTimeout(() => localize(label, "copy"), 2000);
  } catch (error) {
    localize(label, "copy");
    setStatus(error.message, true);
  } finally {
    copy.disabled = false;
  }
});

function renderFilters() {
  const speakerCount = Object.keys(current.speakers || {}).length;
  const reviewCount = current.segments.filter((segment) => segment.review).length;
  const filters = $("filters");
  $("include-review").closest("label").hidden = reviewCount === 0;
  filters.hidden = speakerCount <= 1 && reviewCount === 0;
  const keys = new Map([["all", "all"]]);
  if (reviewCount > 0) keys.set("review", "reviewFilter");
  if (speakerCount > 1) {
    for (const [key, label] of names) keys.set(key, label);
  }
  if (!keys.has(filter)) filter = "all";
  if (filters.hidden) return;
  filters.replaceChildren(...Array.from(keys, ([key, label]) => {
    if (specialSpeakers.has(key) && !current.segments.some((segment) => speakerKey(segment) === key)
      && !Array.from(drafts.values()).some((draft) => draft.speakerKey === key) && key !== filter) return null;
    const item = button(label, "filter");
    if (key === "review") localize(item, label, "data-i18n", reviewCount);
    else if (!key.startsWith("id:")) localize(item, label);
    item.dataset.filter = key;
    if (voices.has(key)) item.dataset.voice = voices.get(key);
    item.setAttribute("aria-pressed", String(key === filter));
    item.addEventListener("click", () => {
      if (filter === key || (editForm && !editForm.commit())) return;
      filter = key;
      renderFilters();
      filters.querySelector(`[aria-pressed="true"]`)?.focus();
      renderSegments();
      transcript.scrollTop = 0;
      syncHighlight(true);
    });
    return item;
  }).filter(Boolean));
}

function upperBound(entries, time) {
  let low = 0;
  let high = entries.length;
  while (low < high) {
    const middle = Math.floor((low + high) / 2);
    if (entries[middle].start <= time) low = middle + 1;
    else high = middle;
  }
  return low;
}

function withEndBounds(entries) {
  let maxEnd = -Infinity;
  return entries.map((entry) => {
    maxEnd = Math.max(maxEnd, entry.end);
    return {...entry, maxEnd};
  });
}

function mapWords(data) {
  const result = data.segments.map(() => []);
  const owners = new Map();
  const candidates = [];
  data.segments.forEach((segment, index) => {
    if (segment.word_indices) {
      for (const wordIndex of segment.word_indices) owners.set(wordIndex, index);
      return;
    }
    candidates.push({
      start: segment.start,
      end: segment.end,
      index,
      key: "original_speaker_id" in segment ? speakerKey({
        speaker: segment.original_speaker,
        speaker_id: segment.original_speaker_id,
      }) : speakerKey(segment),
    });
  });
  const segments = withEndBounds(candidates.sort((a, b) => a.start - b.start));
  const tolerance = 0.000001;
  for (const [wordIndex, word] of data.words.entries()) {
    const owner = owners.get(wordIndex);
    if (owner !== undefined) {
      result[owner].push(word);
      continue;
    }
    const last = upperBound(segments, word.start + tolerance) - 1;
    let best;
    for (let index = last; index >= 0 && segments[index].maxEnd + tolerance >= word.end; index--) {
      const segment = segments[index];
      if (segment.end + tolerance < word.end) continue;
      if (!best) best = segment;
      if (segment.key === speakerKey(word)) {
        best = segment;
        break;
      }
    }
    if (best) result[best.index].push(word);
  }
  return result;
}

function timedText(container, words, text) {
  const tokens = [];
  let joined = "";
  for (const word of words) {
    const token = word.text.trim();
    if (!token) continue;
    if (joined && !/^[,.;:!?…)\]»]/u.test(token) && !/[¿¡(\[«]$/u.test(joined)) joined += " ";
    const start = joined.length;
    joined += token;
    tokens.push({start, end: joined.length, word});
  }

  // Conserva los tiempos de los extremos intactos al editar; no inventa tiempos nuevos.
  let prefix = 0;
  let suffix = 0;
  const commonLength = Math.min(joined.length, text.length);
  while (prefix < commonLength && joined[prefix] === text[prefix]) prefix++;
  while (suffix < commonLength - prefix && joined.at(-suffix - 1) === text.at(-suffix - 1)) suffix++;
  const delta = text.length - joined.length;
  const spans = [];
  let cursor = 0;
  for (const token of tokens) {
    let {start, end} = token;
    if (end > prefix || (end === prefix && !/\s|[,.;:!?…)\]»]/u.test(text[end] ?? " "))) {
      if (start < joined.length - suffix) continue;
      start += delta;
      end += delta;
      if (start && /[\p{L}\p{N}]/u.test(text[start - 1]) && /^[\p{L}\p{N}]/u.test(text[start])) continue;
    }
    if (cursor < start) container.append(text.slice(cursor, start));
    const span = node("span", "word", text.slice(start, end));
    span.dataset.start = token.word.start;
    span.dataset.end = token.word.end;
    container.append(span);
    spans.push({start: token.word.start, end: token.word.end, element: span});
    cursor = end;
  }
  if (cursor < text.length) container.append(text.slice(cursor));
  return withEndBounds(spans.sort((a, b) => a.start - b.start));
}

function changeDraft(index, values) {
  drafts.set(index, {...drafts.get(index), ...values});
  const change = {index, ...values};
  if (values.speakerKey !== undefined) {
    if (values.speakerKey.startsWith("id:")) change.speaker_id = values.speakerKey.slice(3);
    else {
      change.speaker_id = null;
      change.speaker = values.speakerKey.slice(7);
    }
    delete change.speakerKey;
  }
  queueSave("segments", {segments: [change]});
  if (values.speakerKey !== undefined) rebuildWaveform();
}

function startEditing(index, paragraph, editButton, repaint) {
  if (editForm && !editForm.commit()) return;
  selectionRequest++;
  const original = drafts.get(index)?.text ?? current.segments[index].text;
  const editor = node("form", "segment-editor");
  const textarea = node("textarea");
  textarea.required = true;
  textarea.value = original;
  localize(textarea, "segmentText", "data-i18n-aria");
  const apply = localize(button("", "primary"), "apply");
  apply.type = "submit";
  const cancel = localize(button(""), "cancel");
  editor.append(textarea, apply, cancel);
  paragraph.after(editor);
  paragraph.hidden = true;
  editButton.disabled = true;

  function close(focus = true) {
    editor.remove();
    editForm = undefined;
    paragraph.hidden = false;
    editButton.disabled = false;
    if (focus) editButton.focus();
  }

  function commit() {
    const value = textarea.value.trim();
    textarea.setCustomValidity(value ? "" : t("emptySegment"));
    if (!textarea.reportValidity()) return false;
    close(false);
    if (value !== original) {
      changeDraft(index, {text: value});
      repaint(value);
    }
    return true;
  }

  editor.addEventListener("submit", (event) => {
    event.preventDefault();
    if (commit()) editButton.focus();
  });
  editor.addEventListener("keydown", (event) => {
    if (event.key === "Escape") close();
  });
  cancel.addEventListener("click", () => close());
  editForm = {close, commit, changed: () => textarea.value.trim() !== original};
  textarea.addEventListener("input", () => textarea.setCustomValidity(""));
  textarea.focus();
}

function renderSegments() {
  const fragment = document.createDocumentFragment();
  const entries = [];
  current.segments.forEach((segment, index) => {
    const draft = drafts.get(index);
    const key = draft?.speakerKey ?? speakerKey(segment);
    if (filter !== "all" && (filter === "review" ? !segment.review : key !== filter)) return;
    const block = node("article", "segment");
    block.dataset.voice = voices.get(key) ?? "";
    if (current.has_audio) block.dataset.playable = "";
    const body = node("div", "segment-body");
    const header = node("div", "segment-heading");
    const time = button(timestamp(segment.start), "timestamp");
    time.disabled = !current.has_audio;
    localize(time, "playSegment", "data-i18n-title");
    time.addEventListener("click", () => seek(segment.start, true));

    if (current.diarization_enabled !== false) {
      const select = node("select", "segment-speaker");
      localize(select, "speakerAt", "data-i18n-aria", timestamp(segment.start));
      for (const [value, name] of names) {
        const option = node("option", "", name);
        option.value = value;
        if (specialSpeakers.has(value)) localize(option, name);
        select.append(option);
      }
      select.value = key;
      select.addEventListener("change", () => {
        const removesBlock = filter !== "all" && filter !== "review" && filter !== select.value;
        if (removesBlock && editForm && !editForm.commit()) {
          select.value = drafts.get(index)?.speakerKey ?? speakerKey(current.segments[index]);
          return;
        }
        changeDraft(index, {speakerKey: select.value});
        block.dataset.voice = voices.get(select.value) ?? "";
        renderFilters();
        if (removesBlock) renderSegments();
      });
      header.append(select);
    }
    if (segment.review) header.append(localize(node("span", "badge review-badge"), "review"));
    if (segment.overlap) header.append(localize(node("span", "badge"), "overlap"));
    const actions = node("div", "segment-actions");
    const edit = button("", "subtle");
    edit.append(icon("edit"), localize(node("span"), "edit"));
    actions.append(edit);
    if (index > 0 && filter === "all") {
      const merge = localize(button("", "subtle"), "mergePrevious", "data-i18n-title");
      merge.append(icon("up"), localize(node("span"), "merge"));
      merge.addEventListener("click", () => {
        if (editForm && !editForm.commit()) return;
        transcript.inert = true;
        queueSave("merge", {index});
      });
      actions.append(merge);
    }
    header.append(actions);
    const text = node("p", "segment-text");
    const entry = {start: segment.start, end: segment.end, element: block};
    function repaint(value) {
      text.replaceChildren();
      entry.words = timedText(text, wordsBySegment[index], value);
      renderSearch();
      syncHighlight();
    }
    entry.words = timedText(text, wordsBySegment[index], draft?.text ?? segment.text);
    edit.addEventListener("click", () => startEditing(index, text, edit, repaint));
    block.addEventListener("click", (event) => {
      if (event.target.closest("button, select, form, input, textarea") || window.getSelection()?.toString()) return;
      const word = event.target.closest(".word");
      seek(word ? Number(word.dataset.start) : segment.start, true);
    });
    body.append(header, text);
    block.append(time, body);
    fragment.append(block);
    entries.push(entry);
  });
  if (!entries.length) fragment.append(localize(node("p", "empty"), "noSegments"));
  transcript.replaceChildren(fragment);
  let maxEnd = -Infinity;
  visible = entries.sort((a, b) => a.start - b.start);
  for (const entry of visible) {
    maxEnd = Math.max(maxEnd, entry.end);
    entry.maxEnd = maxEnd;
  }
  renderSearch();
  syncHighlight();
}

function renderSearch(reset = false) {
  const query = $("search-input").value.trim();
  for (const mark of transcript.querySelectorAll(".search-hit")) {
    const parent = mark.parentNode;
    mark.replaceWith(mark.textContent);
    parent.normalize();
  }
  searchMatches = [];
  if (query) {
    const pattern = new RegExp(query.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"), "giu");
    for (const paragraph of transcript.querySelectorAll(".segment-text")) {
      const matches = Array.from(paragraph.textContent.matchAll(pattern), (match) => ({
        start: match.index, end: match.index + match[0].length, marks: [],
      }));
      if (!matches.length) continue;
      const walker = document.createTreeWalker(paragraph, NodeFilter.SHOW_TEXT);
      const parts = [];
      let offset = 0;
      for (let text = walker.nextNode(); text; text = walker.nextNode()) {
        parts.push({text, start: offset});
        offset += text.length;
      }
      // Recorre los rangos de derecha a izquierda para no mover los offsets restantes.
      let partIndex = parts.length - 1;
      for (const match of [...matches].reverse()) {
        while (partIndex >= 0 && parts[partIndex].start >= match.end) partIndex--;
        for (let i = partIndex; i >= 0; i--) {
          const part = parts[i];
          const start = Math.max(0, match.start - part.start);
          const end = Math.min(part.text.length, match.end - part.start);
          if (end <= start) break;
          part.text.splitText(end);
          const hit = part.text.splitText(start);
          const mark = node("mark", "search-hit", hit.data);
          hit.replaceWith(mark);
          match.marks.unshift(mark);
          if (part.start <= match.start) break;
        }
      }
      searchMatches.push(...matches);
    }
  }
  searchIndex = searchMatches.length ? Math.min(reset ? 0 : Math.max(0, searchIndex), searchMatches.length - 1) : -1;
  showSearchMatch(reset);
}

function showSearchMatch(scroll) {
  const match = searchMatches[searchIndex];
  for (const mark of transcript.querySelectorAll(".search-hit.is-selected")) mark.classList.remove("is-selected");
  for (const mark of match?.marks ?? []) mark.classList.add("is-selected");
  const searching = Boolean($("search-input").value.trim());
  $("search-shortcut").hidden = searching;
  $("search-navigation").hidden = !searching;
  $("search-prev").disabled = $("search-next").disabled = searchMatches.length < 2;
  $("search-count").textContent = match ? `${searchIndex + 1} / ${searchMatches.length}`
    : searching ? "0 / 0" : "";
  if (scroll && match) {
    scrollingPausedUntil = performance.now() + 4500;
    automaticScrollUntil = performance.now() + 800;
    const target = match.marks[0].closest(".segment");
    const top = target.getBoundingClientRect().top - transcript.getBoundingClientRect().top;
    const behavior = matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth";
    transcript.scrollTo({top: transcript.scrollTop + top - 12, behavior});
  }
}

function moveSearch(direction) {
  const count = searchMatches.length;
  if (!count) return;
  searchIndex = (searchIndex + direction + count) % count;
  showSearchMatch(true);
}

$("search-input").addEventListener("input", () => renderSearch(true));
$("search-input").addEventListener("keydown", (event) => {
  if (!["Enter", "ArrowUp", "ArrowDown"].includes(event.key)) return;
  event.preventDefault();
  moveSearch(event.key === "ArrowUp" || (event.key === "Enter" && event.shiftKey) ? -1 : 1);
});
$("search-prev").addEventListener("click", () => moveSearch(-1));
$("search-next").addEventListener("click", () => moveSearch(1));

function findActive(items, time) {
  for (let index = upperBound(items, time) - 1; index >= 0 && items[index].maxEnd > time; index--) {
    if (time < items[index].end) return items[index];
  }
  return undefined;
}

function syncHighlight(forceScroll = false) {
  const time = audio.currentTime;
  const segment = current?.has_audio ? findActive(visible, time) : undefined;
  if (segment !== activeSegment) {
    activeSegment?.element.classList.remove("is-active");
    segment?.element.classList.add("is-active");
    activeSegment = segment;
    forceScroll = true;
  }
  const word = segment && findActive(segment.words, time);
  if (word !== activeWord) {
    activeWord?.element.classList.remove("is-current");
    word?.element.classList.add("is-current");
    activeWord = word;
    forceScroll ||= !audio.paused;
  }
  scrollPending = Boolean((scrollPending || forceScroll) && segment && $("auto-scroll").checked);
  if (scrollPending && !editForm && performance.now() >= Math.max(scrollingPausedUntil, automaticScrollUntil)) {
    scrollPending = false;
    const target = word?.element ?? segment.element;
    const view = transcript.getBoundingClientRect();
    const bounds = target.getBoundingClientRect();
    if (bounds.top < view.top + 10 || bounds.bottom > view.bottom - 10) {
      automaticScrollUntil = performance.now() + 800;
      const behavior = matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth";
      transcript.scrollTo({top: transcript.scrollTop + bounds.top - view.top - view.height * .25, behavior});
    }
  }
}

function playbackDuration() {
  return current?.has_audio ? (Number.isFinite(audio.duration) ? audio.duration : waveData?.duration ?? 0) : 0;
}

async function loadWaveform() {
  waveRequest?.abort();
  waveData = undefined;
  waveHover = undefined;
  if (wavePointer !== undefined && waveform.hasPointerCapture(wavePointer)) waveform.releasePointerCapture(wavePointer);
  wavePointer = undefined;
  rebuildWaveform();
  if (!current?.has_audio) return;
  const request = new AbortController();
  waveRequest = request;
  try {
    const data = await api(`${runUrl()}/waveform`, {signal: request.signal});
    if (request.signal.aborted) return;
    waveData = data;
    rebuildWaveform();
    renderStats();
    updatePlayback();
  } catch {
    // Audio playback remains available even when peaks cannot be read.
  }
}

function resizeWaveform() {
  const {width, height} = waveform.getBoundingClientRect();
  const ratio = window.devicePixelRatio || 1;
  if (!width || !height || !waveContext || !waveLayerContext) return;
  waveWidth = width;
  waveHeight = height;
  waveform.width = waveLayer.width = Math.round(width * ratio);
  waveform.height = waveLayer.height = Math.round(height * ratio);
  for (const context of [waveContext, waveLayerContext]) {
    context.setTransform(waveform.width / width, 0, 0, waveform.height / height, 0, 0);
  }
  rebuildWaveform();
}

function rebuildWaveform() {
  waveDuration = playbackDuration();
  waveform.toggleAttribute("data-seekable", waveDuration > 0);
  if (!waveWidth) return;
  const theme = getComputedStyle(document.documentElement);
  const color = (name) => theme.getPropertyValue(name).trim();
  wavePalette = {
    played: color("--wave-played"), accent: color("--accent"), guide: color("--text-muted"),
    text: color("--text"), background: color("--surface-elevated"), font: `11px ${color("--mono")}`,
  };
  waveBars = new Path2D();
  const peaks = waveData?.peaks ?? [];
  const trackTop = waveHeight - 4;
  const center = (trackTop - 5) / 2;
  const spacing = waveWidth / peaks.length;
  const barWidth = spacing * .67;
  const layer = waveLayerContext;
  layer.clearRect(0, 0, waveWidth, waveHeight);
  for (const [index, peak] of peaks.entries()) {
    const barHeight = Math.max(2, peak * (trackTop - 10));
    waveBars.roundRect((index + .5) * spacing - barWidth / 2, center - barHeight / 2, barWidth, barHeight, barWidth / 2);
  }
  layer.fillStyle = color("--wave-pending");
  layer.fill(waveBars);
  if (!peaks.length) {
    layer.fillStyle = wavePalette.guide;
    layer.font = wavePalette.font;
    layer.textAlign = "center";
    layer.textBaseline = "middle";
    layer.fillText(t(current?.has_audio ? "waveformUnavailable" : "noAudio"), waveWidth / 2, center, waveWidth);
  }

  layer.fillStyle = color("--border-strong");
  layer.fillRect(0, trackTop, waveWidth, 4);
  if (waveDuration && voices.size) {
    const colors = Array.from({length: voiceColorCount}, (_, index) => color(`--voice-${index}`));
    current.segments.forEach((segment, index) => {
      const voice = voices.get(drafts.get(index)?.speakerKey ?? speakerKey(segment));
      if (voice === undefined) return;
      const left = Math.max(0, segment.start * waveWidth / waveDuration);
      const right = Math.min(waveWidth, segment.end * waveWidth / waveDuration);
      if (right <= left) return;
      layer.fillStyle = colors[voice];
      layer.fillRect(left, trackTop, right - left, 4);
    });
  }
  drawWaveform();
}

function drawWaveform() {
  if (!wavePalette) return;
  const ctx = waveContext;
  ctx.clearRect(0, 0, waveWidth, waveHeight);
  ctx.drawImage(waveLayer, 0, 0, waveWidth, waveHeight);
  if (!waveDuration) return;
  const played = Math.min(waveWidth, audio.currentTime / waveDuration * waveWidth);
  ctx.save();
  ctx.clip(waveBars);
  ctx.fillStyle = wavePalette.played;
  ctx.fillRect(0, 0, played, waveHeight);
  ctx.restore();
  ctx.fillStyle = wavePalette.accent;
  ctx.fillRect(Math.min(waveWidth - 1.5, Math.max(0, played - .75)), 0, 1.5, waveHeight);

  if (waveHover === undefined) return;
  const x = waveHover * waveWidth;
  ctx.fillStyle = wavePalette.guide;
  ctx.fillRect(Math.min(x, waveWidth - 1), 0, 1, waveHeight - 4);
  const label = timestamp(waveHover * waveDuration);
  ctx.font = wavePalette.font;
  ctx.textAlign = "left";
  ctx.textBaseline = "middle";
  const labelWidth = ctx.measureText(label).width + 10;
  const left = x + labelWidth + 6 <= waveWidth ? x + 5 : Math.max(0, x - labelWidth - 5);
  ctx.fillStyle = wavePalette.background;
  ctx.fillRect(left, 1, labelWidth, 17);
  ctx.fillStyle = wavePalette.text;
  ctx.fillText(label, left + 5, 9.5);
}

function moveWavePointer(event) {
  if (!waveDuration) return;
  const bounds = waveform.getBoundingClientRect();
  waveHover = Math.max(0, Math.min(1, (event.clientX - bounds.left) / bounds.width));
  if (event.pointerId === wavePointer) seek(waveHover * waveDuration);
  else drawWaveform();
}

waveform.addEventListener("pointerdown", (event) => {
  if (!waveDuration || wavePointer !== undefined || !event.isPrimary || event.button !== 0) return;
  wavePointer = event.pointerId;
  waveform.setPointerCapture(wavePointer);
  moveWavePointer(event);
});
waveform.addEventListener("pointermove", (event) => {
  if (event.isPrimary && (wavePointer === undefined || event.pointerId === wavePointer)) moveWavePointer(event);
});
waveform.addEventListener("pointerup", (event) => {
  if (event.pointerId === wavePointer) moveWavePointer(event);
});
waveform.addEventListener("lostpointercapture", (event) => {
  if (event.pointerId !== wavePointer) return;
  wavePointer = undefined;
  const bounds = waveform.getBoundingClientRect();
  if (event.pointerType !== "mouse" || event.clientX < bounds.left || event.clientX >= bounds.right
    || event.clientY < bounds.top || event.clientY >= bounds.bottom) {
    waveHover = undefined;
    drawWaveform();
  }
});
waveform.addEventListener("pointerleave", () => {
  if (wavePointer !== undefined) return;
  waveHover = undefined;
  drawWaveform();
});
new ResizeObserver(resizeWaveform).observe(waveform, {box: "device-pixel-content-box"});
window.addEventListener("resize", resizeWaveform);

function updatePlayback() {
  const duration = playbackDuration();
  if (duration !== waveDuration) rebuildWaveform();
  $("progress").max = duration;
  $("progress").value = audio.currentTime;
  $("progress").disabled = !duration;
  $("progress").setAttribute("aria-valuetext", timestamp(audio.currentTime));
  const time = `${timestamp(audio.currentTime)} / ${timestamp(duration)}`;
  if ($("time").value !== time) $("time").value = time;
  const play = $("play");
  const label = t(audio.paused ? "play" : "pause");
  if (play.getAttribute("aria-label") !== label) {
    play.setAttribute("aria-label", label);
    play.querySelector("use").setAttribute("href", audio.paused ? "#icon-play" : "#icon-pause");
  }
  for (const id of ["play", "back", "forward", "speed", "volume"]) $(id).disabled = !current?.has_audio;
  drawWaveform();
}

function tick() {
  updatePlayback();
  syncHighlight();
  frame = audio.paused ? 0 : requestAnimationFrame(tick);
}

function playAudio() {
  audio.play().catch((error) => {
    if (error.name !== "AbortError") setStatus(() => t("playbackFailed", error.message));
  });
}

function seek(time, play = false) {
  if (!current?.has_audio) return;
  audio.currentTime = Math.max(0, Number.isFinite(audio.duration) ? Math.min(time, audio.duration) : time);
  updatePlayback();
  syncHighlight(true);
  if (play) playAudio();
}

function togglePlay() {
  if (!current?.has_audio) return;
  if (audio.paused) playAudio();
  else audio.pause();
}

function pauseAutoScroll() {
  automaticScrollUntil = 0;
  scrollingPausedUntil = performance.now() + 4500;
}

transcript.addEventListener("wheel", pauseAutoScroll, {passive: true});
transcript.addEventListener("touchmove", pauseAutoScroll, {passive: true});
transcript.addEventListener("scroll", () => {
  if (performance.now() > automaticScrollUntil) pauseAutoScroll();
}, {passive: true});
audio.addEventListener("play", () => {
  if (!frame) frame = requestAnimationFrame(tick);
});
for (const event of ["loadedmetadata", "durationchange", "seeked", "pause", "ended", "emptied"]) {
  audio.addEventListener(event, () => {
    updatePlayback();
    syncHighlight();
  });
}
$("play").addEventListener("click", togglePlay);
$("back").addEventListener("click", () => seek(audio.currentTime - 5));
$("forward").addEventListener("click", () => seek(audio.currentTime + 5));
$("progress").addEventListener("input", (event) => seek(Number(event.target.value)));
$("progress").addEventListener("keydown", (event) => {
  if (!["ArrowLeft", "ArrowRight", "ArrowDown", "ArrowUp"].includes(event.key)) return;
  event.preventDefault();
  const direction = event.key === "ArrowLeft" || event.key === "ArrowDown" ? -1 : 1;
  seek(audio.currentTime + direction);
});
$("speed").addEventListener("change", (event) => { audio.playbackRate = Number(event.target.value); });
$("volume").addEventListener("input", (event) => { audio.volume = Number(event.target.value); });
audio.addEventListener("loadedmetadata", () => {
  audio.playbackRate = Number($("speed").value);
  if (current) renderStats();
});
$("auto-scroll").addEventListener("change", () => {
  scrollingPausedUntil = 0;
  syncHighlight(true);
});
document.addEventListener("keydown", (event) => {
  if (deleteDialog.open || updateDialog.open) return;
  if (!event.defaultPrevented && !event.altKey && (event.ctrlKey || event.metaKey)
    && event.key.toLowerCase() === "f" && current && !$("new-dialog").open && !$("record-dialog").open) {
    event.preventDefault();
    $("search-input").select();
    $("search-input").focus();
    return;
  }
  if (event.defaultPrevented || event.altKey || event.ctrlKey || event.metaKey || $("new-dialog").open || $("record-dialog").open
    || event.target.closest("input, textarea, select, [contenteditable]") || !current?.has_audio) return;
  if (event.code === "Space" && !event.target.closest("button, a")) {
    event.preventDefault();
    if (!event.repeat) togglePlay();
  }
  if (event.key === "ArrowLeft" || event.key === "ArrowRight") {
    event.preventDefault();
    seek(audio.currentTime + (event.key === "ArrowLeft" ? -5 : 5));
  }
});

function queueSave(operation, payload) {
  selectionRequest++;
  saveQueue.push({operation, payload});
  if (!saveError) startSaving();
}

function startSaving() {
  if (saveTask || !saveQueue.length) return;
  saveError = undefined;
  setStatus(() => t("saving"));
  saveTask = savePending().finally(() => { saveTask = undefined; });
}

async function savePending() {
  try {
    while (saveQueue.length) {
      const {operation, payload} = saveQueue[0];
      current = await post(`${runUrl()}/${operation}`, {...payload, revision: current.revision});
      saveQueue.shift();
      if (operation === "merge") {
        const scroll = transcript.scrollTop;
        drafts.clear();
        wordsBySegment = mapWords(current);
        renderStats();
        renderFilters();
        renderSegments();
        rebuildWaveform();
        transcript.scrollTop = scroll;
        transcript.inert = false;
      } else if (operation === "rename") {
        refreshSpeakerLabels();
      }
    }
    drafts.clear();
    setStatus(() => t("saved"));
  } catch (error) {
    saveError = error;
    setStatus(error.message, true);
  }
}

$("retry-save").addEventListener("click", startSaving);

function pendingNames() {
  const mapping = {...(current?.speaker_names ?? current?.speakers)};
  for (const {operation, payload} of saveQueue) {
    if (operation === "rename") Object.assign(mapping, payload.speaker_map);
  }
  return mapping;
}

function renameChangesExist() {
  const mapping = pendingNames();
  return Array.from($("speakers").querySelectorAll("input"))
    .some((input) => input.value.trim() !== displaySpeakerName(mapping[input.dataset.speakerId]));
}

function flushNames() {
  clearTimeout(renameTimer);
  const mapping = pendingNames();
  const changes = Object.fromEntries(Array.from($("speakers").querySelectorAll("input"), (input) => [
    input.dataset.speakerId, input.value.trim(),
  ]).filter(([id, name]) => name && name !== displaySpeakerName(mapping[id])));
  if (Object.keys(changes).length) queueSave("rename", {speaker_map: changes});
}

$("rename").addEventListener("input", () => {
  selectionRequest++;
  clearTimeout(renameTimer);
  renameTimer = setTimeout(flushNames, 700);
});
$("rename").addEventListener("focusout", flushNames);
$("rename").addEventListener("submit", (event) => event.preventDefault());
$("rename").addEventListener("keydown", (event) => {
  if (event.key !== "Enter") return;
  event.preventDefault();
  flushNames();
});
window.addEventListener("beforeunload", (event) => {
  if (saveQueue.length || editForm?.changed() || renameChangesExist()) {
    event.preventDefault();
    event.returnValue = "";
  }
});

new ResizeObserver(updateTitleMarquee).observe(sourceTitle);

$("github-link").addEventListener("click", (event) => {
  event.preventDefault();
  const href = event.currentTarget.href;
  void post("/api/open-repo", {}).catch(() => window.open(href, "_blank", "noopener,noreferrer"));
});

const updateBanner = $("update-banner");
const updateDialog = $("update-dialog");
const dismissedUpdateKey = "scribu-dismissed-update";
let availableUpdate;

function renderUpdate() {
  if (!availableUpdate) return;
  const {latest_version, current_version} = availableUpdate;
  updateBanner.textContent = t("updateBadge", latest_version);
  $("update-message").textContent = t("updateMessage", latest_version, current_version);
}

function openUpdateDialog() {
  updateDialog.returnValue = "";
  updateDialog.showModal();
}

async function checkForUpdate() {
  const data = await api("/api/update-check").catch(() => null);
  if (data?.update_available !== true) return;
  availableUpdate = data;
  renderUpdate();
  updateBanner.hidden = false;
  if (localStorage.getItem(dismissedUpdateKey) !== data.latest_version) openUpdateDialog();
}

updateBanner.addEventListener("click", openUpdateDialog);
updateDialog.addEventListener("close", () => {
  if (updateDialog.returnValue !== "github") {
    localStorage.setItem(dismissedUpdateKey, availableUpdate.latest_version);
  }
});
$("open-release").addEventListener("click", () => {
  void post("/api/open-release", {url: availableUpdate.release_url}).catch(() => {});
  updateDialog.close("github");
});

function refreshUiLanguage() {
  document.documentElement.lang = uiLanguage;
  document.title = t("pageTitle");
  numeric = new Intl.NumberFormat(uiLanguage, {useGrouping: "always"});
  document.querySelectorAll(translationSelector).forEach(translate);
  renderUpdate();
  renderRuns();
  if (current) {
    renderStats();
    refreshSpeakerLabels();
  }
  renderStatus();
  renderJobStatus();
  rebuildWaveform();
  updatePlayback();
}

$("ui-lang").addEventListener("click", () => {
  uiLanguage = uiLanguage === "es" ? "en" : "es";
  localStorage.setItem("scribu-ui-lang", uiLanguage);
  refreshUiLanguage();
});

const jobLanguage = $("job-language");

function resetAsrLanguage() {
  jobLanguage.value = chooseAsrLanguage(
    localStorage.getItem("scribu-asr-lang"),
    systemLanguage,
    Array.from(jobLanguage.options, (option) => option.value),
  );
}

jobLanguage.addEventListener("change", () => localStorage.setItem("scribu-asr-lang", jobLanguage.value));

function openJobDialog() {
  if ($("new-dialog").open) return;
  if (!$("job-form").inert) resetAsrLanguage();
  $("new-dialog").showModal();
}

$("new-run").addEventListener("click", openJobDialog);
$("dropzone").addEventListener("click", () => $("file").click());
for (const id of ["choose-file", "sidebar-drop"]) {
  $(id).addEventListener("click", () => {
    openJobDialog();
    if (!$("job-form").inert) $("file").click();
  });
}

function selectMedia(media) {
  selectedMedia = media;
  $("file-name").removeAttribute("data-i18n");
  $("file-name").textContent = media.name;
  if (media.audioPath) {
    $("file-hint").removeAttribute("data-i18n");
    $("file-hint").textContent = recordingTime(media.duration);
  } else {
    localize($("file-hint"), "fileHint");
  }
  if (!$("job-form").inert) {
    $("job-status").hidden = $("job-progress").hidden = $("job-log-details").hidden = $("open-result").hidden = true;
  }
}

$("file").addEventListener("change", () => {
  const file = $("file").files[0];
  if (file) selectMedia({name: file.name, file});
  $("file").value = "";
});

const recordDialog = $("record-dialog");
const recordMode = $("record-mode");
const recordEndpoint = "/api/recorder";
let recordStatus = {recording: false, elapsed_sec: 0, level: 0};
let recordDevices;
let recordBusy = false;
let recordTimer;
let recordPoll;
let recordError;

function recordingTime(seconds) {
  const tenths = Math.floor(seconds * 10);
  const minutes = String(Math.floor(tenths / 600)).padStart(2, "0");
  const remaining = String(Math.floor(tenths / 10) % 60).padStart(2, "0");
  return `${minutes}:${remaining}.${tenths % 10}`;
}

function showRecordError(key) {
  recordError = key;
  $("record-error").hidden = !key;
  if (key) localize($("record-error"), key);
}

function renderRecorder() {
  const active = recordStatus.recording;
  const loopbacks = recordDevices?.loopback.length ?? 0;
  const microphones = recordDevices?.microphones.length ?? 0;
  for (const option of recordMode.options) {
    option.disabled = !active && (
      (option.value !== "mic" && !loopbacks) || (option.value !== "system" && !microphones)
    );
  }
  if (active) recordMode.value = recordStatus.mode;
  else if (recordMode.selectedOptions[0]?.disabled) {
    const available = Array.from(recordMode.options).find((option) => !option.disabled);
    if (available) recordMode.value = available.value;
  }
  recordMode.disabled = recordBusy || active || !recordDevices?.available;
  for (const [source, visible] of [
    ["loopback", loopbacks > 1 && recordMode.value !== "mic"],
    ["mic", microphones > 1 && recordMode.value !== "system"],
  ]) {
    $(`record-${source}-row`).hidden = !visible;
    $(`record-${source}`).disabled = recordBusy || active;
  }
  $("record-btn").toggleAttribute("data-recording", active);
  localize($("record-btn-label"), active ? "recordResume" : "record");
  localize($("record-action"), active ? "recordStop" : "recordStart");
  $("record-action").disabled = recordBusy || (!active && !recordDevices?.available);
  $("record-clock").textContent = recordingTime(recordStatus.elapsed_sec);
  $("record-level").style.transform = `scaleX(${recordStatus.level})`;
  $("record-meter").setAttribute("aria-valuenow", Math.round(recordStatus.level * 100));
}

function setRecordDevices(devices) {
  recordDevices = devices;
  for (const [id, options, defaultId] of [
    ["record-loopback", devices.loopback, devices.default_loopback],
    ["record-mic", devices.microphones, devices.default_mic],
  ]) {
    const select = $(id);
    const previous = select.value;
    select.replaceChildren(...options.map(({id, name}) => new Option(name, id)));
    if (options.some(({id}) => String(id) === previous)) select.value = previous;
    else if (options.some(({id}) => id === defaultId)) select.value = String(defaultId);
  }
}

function pauseRecorderPolling() {
  clearTimeout(recordTimer);
  recordPoll?.abort();
}

function scheduleRecorderPoll() {
  clearTimeout(recordTimer);
  if (recordStatus.recording && !recordBusy) recordTimer = setTimeout(pollRecorder, 150);
}

async function pollRecorder() {
  const controller = new AbortController();
  recordPoll = controller;
  try {
    const status = await api(`${recordEndpoint}/status`, {signal: controller.signal});
    if (controller.signal.aborted) return;
    recordStatus = status;
    if (status.error) showRecordError("recordFailed");
    else if (recordError === "recordConnection") showRecordError(null);
    renderRecorder();
  } catch {
    if (!controller.signal.aborted) showRecordError("recordConnection");
  } finally {
    if (!controller.signal.aborted) scheduleRecorderPoll();
  }
}

$("record-btn").addEventListener("click", async () => {
  recordDialog.showModal();
  if (recordBusy) return;
  pauseRecorderPolling();
  recordBusy = true;
  showRecordError(null);
  renderRecorder();
  try {
    const [devices, status] = await Promise.all([
      api(`${recordEndpoint}/devices`), api(`${recordEndpoint}/status`),
    ]);
    setRecordDevices(devices);
    recordStatus = status;
    if (!devices.available && !status.recording) showRecordError("recordUnavailable");
    else if (status.error) showRecordError("recordFailed");
  } catch {
    showRecordError("recordConnection");
  } finally {
    recordBusy = false;
    renderRecorder();
    scheduleRecorderPoll();
  }
});

recordMode.addEventListener("change", renderRecorder);

$("record-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  if (recordBusy) return;
  pauseRecorderPolling();
  recordBusy = true;
  showRecordError(null);
  renderRecorder();
  try {
    if (recordStatus.recording) {
      const {audio_path, filename, duration_sec} = await post(`${recordEndpoint}/stop`, {});
      recordStatus = {recording: false, elapsed_sec: duration_sec, level: 0};
      recordDialog.close();
      selectMedia({name: filename, audioPath: audio_path, duration: duration_sec});
      openJobDialog();
    } else {
      const deviceId = (id) => $(id).value === "" ? null : Number($(id).value);
      recordStatus = await post(`${recordEndpoint}/start`, {
        mode: recordMode.value, loopback_device: deviceId("record-loopback"), mic_device: deviceId("record-mic"),
      });
    }
  } catch (error) {
    showRecordError(Object.hasOwn(I18N[uiLanguage], error.code) ? error.code : "recordFailed");
    await pollRecorder();
  } finally {
    recordBusy = false;
    renderRecorder();
    scheduleRecorderPoll();
  }
});

function isFileDrag(event) {
  return event.dataTransfer?.types.includes("Files");
}

function resetDrop() {
  dragDepth = 0;
  $("drop-overlay").hidden = true;
}

window.addEventListener("dragenter", (event) => {
  if (!isFileDrag(event)) return;
  event.preventDefault();
  dragDepth++;
  if ($("job-form").inert || $("record-dialog").open) return;
  const container = $("new-dialog").open ? $("new-dialog") : document.body;
  const overlay = $("drop-overlay");
  if (overlay.parentNode !== container) container.append(overlay);
  overlay.hidden = false;
});
window.addEventListener("dragover", (event) => {
  if (!isFileDrag(event)) return;
  event.preventDefault();
  event.dataTransfer.dropEffect = $("job-form").inert || $("record-dialog").open ? "none" : "copy";
});
window.addEventListener("dragleave", () => {
  if (dragDepth > 0 && --dragDepth === 0) resetDrop();
});
window.addEventListener("dragend", resetDrop);
window.addEventListener("blur", resetDrop);
$("new-dialog").addEventListener("close", resetDrop);
window.addEventListener("drop", (event) => {
  if (!isFileDrag(event)) return;
  event.preventDefault();
  resetDrop();
  if ($("job-form").inert || $("record-dialog").open) return;
  const extensions = $("file").accept.split(",").filter((type) => type.startsWith("."));
  const file = Array.from(event.dataTransfer.files).find((item) => {
    const extension = item.name.slice(item.name.lastIndexOf(".")).toLowerCase();
    return extensions.includes(extension);
  });
  if (file) {
    selectMedia({name: file.name, file});
    openJobDialog();
  } else {
    openJobDialog();
    showJobStatus(() => t("invalidMedia"));
  }
});

function renderJobStatus() {
  $("job-status").textContent = typeof jobStatusMessage === "function" ? jobStatusMessage() : jobStatusMessage ?? "";
}

function showJobStatus(message, progress, log) {
  jobStatusMessage = message;
  renderJobStatus();
  $("job-status").hidden = false;
  const bar = $("job-progress");
  bar.hidden = progress === undefined;
  if (typeof progress === "number") bar.value = progress;
  else bar.removeAttribute("value");
  if (log) {
    const area = $("job-log");
    const bottom = area.scrollHeight - area.scrollTop - area.clientHeight < 28;
    const text = log.join("\n");
    $("job-log-details").hidden = !log.length;
    if (text !== area.textContent) area.textContent = text;
    if (bottom) area.scrollTop = area.scrollHeight;
  }
}

const jobStageKeys = new Map([
  ["starting", "jobStarting"],
  ["audio", "jobAudio"],
  ["diarization", "jobDiarization"],
  ["asr", "jobAsr"],
  ["export", "jobExport"],
  ["done", "jobDone"],
  ["error", "jobError"],
]);

function jobStageLabel(job) {
  const stage = job.status === "running" ? job.stage : job.status;
  if (stage === "download") {
    const match = job.stage_label?.match(/^Descargando (.+) \((\d+) %\)…$/);
    return match ? t("jobDownloadModel", match[1], match[2]) : t("jobDownload");
  }
  if (uiLanguage === "es" && job.stage_label) return job.stage_label;
  if (stage === "asr") {
    if (job.stage_label === I18N.es.jobTranscribing) return t("jobTranscribing");
    const chunk = job.stage_label?.match(/\bbloque\s+(\d+)/i)?.[1];
    if (chunk) return t("jobChunk", chunk);
  }
  if (stage === "diarization") {
    for (const key of ["jobAnalyzing", "jobVoices"]) {
      if (job.stage_label === I18N.es[key]) return t(key);
    }
  }
  const key = jobStageKeys.get(stage);
  return key ? t(key) : job.stage_label ?? "";
}

function showCompletedTranscription(closeDialog = true) {
  if (closeDialog && $("new-dialog").open) $("new-dialog").close();
  setStatus(() => t("success"), false, true);
}

async function followJob(job, media) {
  while (true) {
    const update = job;
    showJobStatus(() => `${jobStageLabel(update)} · ${Math.round(update.progress * 100)} %`, update.progress, update.log);
    if (job.status !== "running") break;
    await new Promise((resolve) => setTimeout(resolve, 850));
    job = await api(`/api/jobs/${encodeURIComponent(job.job_id)}`);
  }
  if (job.status === "done") {
    resultId = job.run_id;
    await refreshRuns();
    if (current?.id === resultId || await selectRun(resultId)) {
      showCompletedTranscription(selectedMedia === media);
    } else {
      $("open-result").hidden = false;
    }
  } else {
    $("job-log-details").open = true;
  }
}

$("job-speakers").addEventListener("change", (event) => {
  const disabled = event.target.value === "none";
  $("min-speaker-sec").disabled = disabled;
  $("job-diarizer").disabled = disabled;
});

$("job-form").addEventListener("invalid", (event) => {
  const details = event.target.closest(".advanced-options");
  if (details) details.open = true;
}, true);

$("job-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const media = selectedMedia;
  if (!media) {
    showJobStatus(() => t("missingMedia"));
    return;
  }
  const data = Object.fromEntries(new FormData(event.currentTarget));
  localStorage.setItem("scribu-asr-lang", data.language);
  data.diarize = data.speakers !== "none";
  data.speakers = data.diarize ? Number(data.speakers) : 0;
  if (data.diarize) data.min_speaker_sec = Number(data.min_speaker_sec);
  data.mode = $("keep-disfluencies").checked ? "verbatim" : "clean";
  data.enhance_audio = $("enhance-audio").checked;
  $("job-form").inert = true;
  $("start-job").disabled = true;
  $("open-result").hidden = true;
  $("job-log-details").open = false;
  try {
    let audioPath = media.audioPath;
    if (!audioPath) {
      showJobStatus(() => t("uploading"), null, []);
      const uploaded = await api(`/api/upload?filename=${encodeURIComponent(media.name)}`, {
        method: "POST", headers: {"Content-Type": "application/octet-stream"}, body: media.file,
      });
      audioPath = uploaded.audio_path;
    }
    const job = await post("/api/jobs", {...data, audio_path: audioPath});
    await followJob(job, media);
  } catch (error) {
    showJobStatus(error.message);
  } finally {
    $("job-form").inert = false;
    $("start-job").disabled = false;
  }
});

$("open-result").addEventListener("click", async () => {
  if (current?.id === resultId || await selectRun(resultId)) showCompletedTranscription();
});

async function initialize() {
  resetAsrLanguage();
  refreshUiLanguage();
  void pollRecorder();
  void checkForUpdate();
  try {
    await refreshRuns();
    if (runs.length) await selectRun(runs[0].id);
    else {
      transcript.hidden = true;
      $("empty-view").hidden = false;
    }
  } catch (error) {
    setStatus(error.message);
  }
  if (!current && $("empty-view").hidden) {
    transcript.replaceChildren(localize(node("p", "empty"), "selectRunHint"));
  }
}

initialize();
