"""Where the extension keeps its data and its Omokage model library."""

import logging
import os
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parents[1] / "data"
MODEL_DIR = Path(os.getenv("SD_WEBUI_TAGGER_MODEL_DIR", DATA_DIR / "models")).expanduser()
LOGGER_NAME = "SD-Tagger"
LOGGER_LEVEL = int(os.getenv("SD_WEBUI_TAGGER_LOG_LEVEL", str(logging.INFO)))
LOGGER_COLOR = os.getenv("SD_WEBUI_TAGGER_LOG_COLOR", "1").lower() not in {"0", "false", "none"}
