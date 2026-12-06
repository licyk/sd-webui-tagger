"""Omokage's settings, pinned to what the embedded deployment needs.

Models, presets, engines and the defaults the tab applies stay Omokage's own: they are edited in the
tab and written to ``data/settings.toml`` beside the extension.
"""

from pathlib import Path

from . import config
from .paths import output_dirs

MODEL_DIR_OPTION = "tagger_model_dir"
ORIGINS_OPTION = "tagger_allowed_origins"


def allowed_origins(shared) -> list[str]:
    """The addresses a reverse proxy serves WebUI at, where a browser arrives from another origin."""
    raw = str(shared.opts.data.get(ORIGINS_OPTION) or "")
    return [origin.strip().rstrip("/") for origin in raw.replace(",", "\n").split() if origin.strip()]


def deployment(shared) -> tuple[dict, Path]:
    """The settings Omokage starts with, and the folder its weights are kept in."""
    chosen = str(shared.opts.data.get(MODEL_DIR_OPTION) or "").strip()
    weights = Path(chosen).expanduser() if chosen else config.MODEL_DIR
    settings = {
        "storage_roots": [str(path) for path in dict.fromkeys([config.DATA_DIR, *output_dirs(shared)])],
        "allowed_origins": allowed_origins(shared),
    }
    return settings, weights
