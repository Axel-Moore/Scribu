# Verificación de entornos y API

Windows · NVIDIA GeForce RTX 3090 · driver 621.14. Los dos intérpretes son
locales al proyecto. Para instalar desde la raíz:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup_envs.ps1
```

| Entorno | Python | Torch / torchaudio | `torch.version.cuda` | `torch.cuda.is_available()` | Operación en GPU |
| --- | --- | --- | --- | --- | --- |
| `.envs\asr\python.exe` | 3.11.18 | `2.8.0+cu128` | `12.8` | `True` | `torch.ones(3, device="cuda").sum().item() == 3.0` |
| `.envs\diar\python.exe` | 3.10.22 | `2.1.1+cu121` | `12.1` | `True` | misma comprobación |

`torch.cuda.get_device_name(0)` devolvió `NVIDIA GeForce RTX 3090` en ambos.
En ASR, `torch.cuda.is_bf16_supported()` devolvió `True`. `pip check` pasó
en ambos entornos. Se verificaron imports, CUDA y archivos de configuración
sin descargar pesos de modelo.

## Cohere Transcribe 2.0

- Hub: `CohereLabs/cohere-transcribe-2.0`, revisión
  `48365bd792a8542f8a833ee468c261106a9dc80d`. `AutoProcessor` y `AutoConfig`
  cargados sin token.
- Transformers `5.28.0.dev0`, revisión `eb51461bd0f9510663fb2e7a0bc73dbd29222d7e`.
- `AutoProcessor` → `CohereAsrV2Processor`, con `CohereAsrFeatureExtractor`
  y un tokenizer adicional para el alineamiento CTC.
- `AutoConfig` → `CohereAsrV2Config` (`model_type="cohere_asr_v2"`,
  `dtype=torch.bfloat16`, encoder-decoder). La clase para generar es
  `CohereAsrV2ForConditionalGeneration`, disponible vía
  `AutoModelForSpeechSeq2Seq.from_pretrained(...)` o por importación directa.

Firmas obtenidas con `inspect.signature` (métodos ligados, excepto `generate`;
se conserva el alias `AudioInput` del código fuente):

```python
apply_transcription_request(
    audio: AudioInput | list[AudioInput],
    language: str | list[str | None] | None,
    transcript_mode: str | list[str] = "verbatim",
    tokenize: bool = True,
    **kwargs: Unpack[ProcessingKwargs],
) -> BatchFeature | list[str]

generate(self, input_features=None, attention_mask=None, **kwargs)

decode(token_ids, *args, audio_chunk_index=None, **kwargs)

align_word_timestamps(
    transcriptions: str | list[str],
    alignment_logits: CohereAsrV2AlignmentLogits,
    attention_mask: "torch.Tensor",
    language: str | list[str | None] | None,
    audio_chunk_index: list[tuple[int, int | None]] | None = None,
) -> dict | list[dict]
```

`apply_transcription_request` acepta rutas/URL o arrays mono a 16 kHz.
`language` es obligatorio (`None` detecta; `"es"` fija español). Modos:
`"verbatim"` conserva muletillas y repeticiones; `"clean"` las omite.
`tokenize=False` devuelve `list[str]` de prompts. Con el valor predeterminado
devuelve `BatchFeature` con `input_features`, `attention_mask`,
`decoder_input_ids` y `audio_chunk_index` (pares `(audio, fragmento)`; el
fragmento es `None` si no hubo división). El límite por fragmento es 35 s.

Flujo de implementación:

```python
inputs = processor.apply_transcription_request(audio, language=language)
inputs = inputs.to(model.device, dtype=model.dtype)
outputs = model.generate(**inputs, return_alignment_logits=True, max_new_tokens=256)
texts = processor.decode(outputs.sequences, skip_special_tokens=True)
aligned = processor.align_word_timestamps(
    texts, outputs.alignment_logits, inputs["attention_mask"], language,
    audio_chunk_index=inputs["audio_chunk_index"],
)
```

- `max_new_tokens` se pasa a la generación base y limita tokens nuevos por
  fila. `return_alignment_logits=True` devuelve `CohereAsrV2GenerateOutput`
  con `.sequences` (incluye el prompt) y `.alignment_logits` (CTC a 80 ms
  y logits de inicio/fin a 10 ms). Usar greedy o muestreo, sin beams ni
  múltiples secuencias por fila. **Omitir `return_dict_in_generate`** con
  ese flag: el modelo ya fuerza `True` y pasarlo explícitamente duplica el
  argumento en `super().generate`. Sin alineamiento, el flag estándar
  sí controla si se devuelve un tensor o un resultado estructurado.
- `decode` devuelve `str` para una secuencia y `list[str]` para un lote.
  Con `audio_chunk_index` devuelve siempre `list[str]`, reagrupada por audio
  en orden de fragmentos; para ello necesita el prompt original en cada
  secuencia. Para alinear la salida generada, decodificar **por fila** y
  pasar `audio_chunk_index` recién al alineador para desplazar y reunir
  timestamps. Si las lenguas varían por audio, repetir el idioma por fila
  usando el primer elemento de cada par. Con una transcripción de referencia
  por audio, el alineador también puede alinearla sobre todos sus fragmentos.
- `align_word_timestamps` devuelve un `dict` si recibió `str`, o una
  `list[dict]` si recibió lista (una entrada por audio al proveer el mapa):
  `{"text": str, "chunks": [{"text": str, "timestamp": (inicio, fin)}],
  "unaligned_words": [{"text": str, "index": int}],
  "alignment_error": str | None}`. Tiempos en segundos; `index` es la
  posición de la palabra entre las palabras alineadas y las no alineadas.
  Una incidencia de refinado puede dejar timestamps CTC utilizables.
  `torchaudio.functional.forced_align` se ejecutó en CPU con logits
  sintéticos; torchaudio 2.8 avisa de su retirada en 2.9.

El processor dividió 38 s de audio sintético en dos filas (`[(0, 0), (0, 1)]`).
La decodificación con el índice reunió las dos filas en una entrada. Con
logits CTC sintéticos, el alineador devolvió un único dict en la lista, con
timestamps desplazados por fragmento (`(0.0, 30.0)` y `(30.0, 38.0)`).
También procesó un WAV local y movió el lote a CUDA: features BF16, máscara
booleana e IDs enteros. Una multiplicación de matrices BF16 en CUDA pasó.

## DiariZen

Revisión `844f5555b0a98acd0931511fc641a8c5b8ba92c7`. Import:
`from diarizen.pipelines.inference import DiariZenPipeline`.
`pyannote-audio` viene dentro del repo con cambios propios; `dscore` es
el submódulo. Se verificaron el import de la clase del pipeline y los de las
clases de segmentación WavLM y embedding WeSpeaker. `torchvision`:
`0.16.1+cu121`; NumPy: `1.26.4` con conversión desde tensor verificada.
ONNX Runtime `1.23.2` ofrece `CPUExecutionProvider` y no ofrece
`CUDAExecutionProvider`. El embedding WeSpeaker `pytorch_model.bin`
de la fábrica usa PyTorch, igual que la segmentación.

```python
DiariZenPipeline.from_pretrained(
    repo_id: str, cache_dir: str = None, rttm_out_dir: str = None
) -> "DiariZenPipeline"

DiariZenPipeline.__init__(
    self, diarizen_hub, embedding_model,
    config_parse: Optional[Dict[str, Any]] = None,
    rttm_out_dir: Optional[str] = None,
)

DiariZenPipeline.__call__(self, in_wav, sess_name=None)
```

- La fábrica baja el snapshot completo y el embedding de
  `pyannote/wespeaker-voxceleb-resnet34-LM`. Si `cache_dir` no es `None`,
  fuerza `local_files_only=True` en ambas descargas: para usar una caché
  nueva, poblarla explícitamente antes o dejar `cache_dir=None`.
- La llamada acepta una ruta `str`, `BytesIO` o `ProtocolFile`, conserva
  solo el primer canal y devuelve `pyannote.core.Annotation`. Extraer
  `(segment.start, segment.end, label)` con `itertracks(yield_label=True)`.
  Si se configura `rttm_out_dir`, pasar `sess_name` para escribir el `.rttm`.
- El constructor selecciona `cuda:0` si CUDA está disponible; si no, `cpu`.
  Ni la fábrica ni la llamada aceptan un parámetro de dispositivo. El
  método heredado `.to(torch.device("cpu"))` traslada la instancia ya cargada.
- `min_speakers` / `max_speakers` salen de `config.toml` bajo
  `[clustering.args]` (por defecto `1` / `20` en este modelo). No son
  argumentos de la fábrica ni de la llamada. Para cambiarlos antes de
  construir, cargar el TOML, modificar la copia y pasársela al constructor
  como `config_parse`: este reemplaza **por completo** `inference.args` y
  `clustering.args`. Alternativamente, ajustar los atributos de la instancia
  antes de la llamada. El **VBx predeterminado ignora ambos límites al
  agrupar**; el pipeline sí usa `max_speakers` para limitar hablantes
  simultáneos por frame. `AgglomerativeClustering` sí consume los límites
  globales y, con el mismo mínimo y máximo, intenta usar ese número, sujeto
  a los embeddings disponibles.
- `BUT-FIT/diarizen-wavlm-large-s80-md-v2` (`027b3e221b9d81dce2be794084f1dbd3ba2da403`)
  es público y no gated, al igual que el repo WeSpeaker. Verificado con
  `HfApi.model_info(..., token=False)` y descargando únicamente
  `config.toml` con `hf_hub_download(..., token=False)`. Incluye VBx,
  `seg_duration=16`, `segmentation_step=0.1` (fracción de la ventana)
  y `batch_size=32`.
