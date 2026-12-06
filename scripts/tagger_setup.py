"""WebUI callback entry point; Omokage is imported when the server starts."""

import logging

from modules import script_callbacks

from sd_webui_tagger.host import on_app_started, on_ui_settings, on_ui_tabs

logger = logging.getLogger("SD-Tagger")


def app_started(demo, app):
    try:
        on_app_started(demo, app)
    except Exception:
        logger.exception("Omokage could not be mounted; the Tagger tab will not work")


script_callbacks.on_ui_settings(on_ui_settings)
script_callbacks.on_ui_tabs(on_ui_tabs)
script_callbacks.on_app_started(app_started)
