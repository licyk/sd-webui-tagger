"""Where the extension keeps its data, its Omokage weights and its logs."""

import logging
import os
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parents[1] / "data"
"""Settings, the run database and the model cache, beside the extension rather than in the home folder."""

MODEL_DIR = Path(os.getenv("SD_WEBUI_TAGGER_MODEL_DIR", DATA_DIR / "models")).expanduser()
LOGGER_NAME = os.getenv("SD_WEBUI_TAGGER_LOGGER_NAME", "SD-Tagger")
LOGGER_LEVEL = int(os.getenv("SD_WEBUI_TAGGER_LOGGER_LEVEL", str(logging.INFO)))
LOGGER_COLOR = os.getenv("SD_WEBUI_TAGGER_LOGGER_COLOR", "1").lower() not in {"0", "false", "none"}
