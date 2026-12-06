"""WebUI callback entry point; Omokage is loaded when the Tagger tab is first opened."""

import logging

from modules import script_callbacks, shared

from sd_webui_tagger.host import mount_tagger, on_ui_settings, on_ui_tabs

logger = logging.getLogger("SD-Tagger")
_runtime = None


def on_app_started(demo, app):
    global _runtime
    try:
        _runtime = mount_tagger(demo, app, shared)
    except Exception:
        logger.exception("Could not mount Omokage; the Tagger tab will not work")


def on_unloaded():
    global _runtime
    if _runtime is not None:
        _runtime.unload()
        _runtime = None


script_callbacks.on_ui_settings(on_ui_settings)
script_callbacks.on_ui_tabs(on_ui_tabs)
script_callbacks.on_app_started(on_app_started)
script_callbacks.on_script_unloaded(on_unloaded)
