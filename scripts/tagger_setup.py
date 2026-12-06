"""WebUI callback entry point; Omokage is built when the Tagger tab is first opened."""

import logging

from modules import script_callbacks, shared

from sd_webui_tagger.config import LOGGER_NAME
from sd_webui_tagger.host import MOUNT_PATH, mount_tagger, on_ui_settings, on_ui_tabs

logger = logging.getLogger(LOGGER_NAME)
_runtime = None


def access_urls(demo, shared) -> list[str]:
    """Addresses that open the tagger on its own page. ``--subpath`` is stripped by the proxy."""
    host = getattr(shared.cmd_opts, "server_name", None) or ("0.0.0.0" if getattr(shared.cmd_opts, "listen", False) else "127.0.0.1")
    port = getattr(demo, "server_port", None) or getattr(shared.cmd_opts, "port", None) or 7860
    if host in ("0.0.0.0", "::"):
        host = "127.0.0.1"
    elif ":" in host:
        host = f"[{host}]"
    return [f"http://{host}:{port}{MOUNT_PATH}/"]


def on_app_started(demo, app):
    global _runtime
    try:
        _runtime = mount_tagger(demo, app, shared)
    except Exception:
        logger.exception("Could not mount Omokage; the Tagger tab will not work")
        return
    for url in access_urls(demo, shared):
        print(f"SD WebUI Tagger (Omokage): {url}")


def on_unloaded():
    global _runtime
    if _runtime is not None:
        _runtime.unload()
        _runtime = None


script_callbacks.on_ui_settings(on_ui_settings)
script_callbacks.on_ui_tabs(on_ui_tabs)
script_callbacks.on_app_started(on_app_started)
script_callbacks.on_script_unloaded(on_unloaded)
