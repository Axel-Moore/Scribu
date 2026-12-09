"""Motor local de transcripción y diarización de Scribu."""

import os
from pathlib import Path

__version__ = "0.1.0"


def project_root() -> Path:
    configured = os.environ.get("SCRIBU_ROOT", "").strip()
    if configured:
        candidate = Path(configured)
        if candidate.is_dir():
            return candidate.resolve()
    return Path(__file__).resolve().parents[2]


def models_dir(root: Path | None = None) -> Path:
    return (root or project_root()) / "data" / "models"


def configure_local_caches(root: Path | None = None) -> Path:
    """Dirige las cachés de Hugging Face y PyTorch a <Scribu>/data/models/."""
    base = models_dir(root)
    defaults = {
        "HF_HOME": str(base / "huggingface"),
        "HUGGINGFACE_HUB_CACHE": str(base / "huggingface" / "hub"),
        "TORCH_HOME": str(base / "torch"),
    }
    for key, value in defaults.items():
        if not os.environ.get(key, "").strip():
            os.environ[key] = value
    return base


def suppress_windows_error_dialogs():
    if os.name == "nt":
        import ctypes

        try:
            ctypes.windll.kernel32.SetErrorMode(0x0001 | 0x0002)
        except (AttributeError, OSError):
            pass
