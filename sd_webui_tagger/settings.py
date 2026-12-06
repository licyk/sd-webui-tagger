"""Omokage's own settings, pinned to what the embedded deployment needs.

Everything else — models, presets, engines, the defaults the tab applies — is Omokage's own and is edited
in the tab, then written to ``data/settings.toml`` beside the extension.
"""

from .config import DATA_DIR, MODEL_DIR


def overrides(origins: list[str]) -> dict:
    """Omokage's model library and storage, and the proxy origins a browser arrives from."""
    return {"storage_roots": [str(DATA_DIR)], "allowed_origins": origins, "model_dir": str(MODEL_DIR)}
