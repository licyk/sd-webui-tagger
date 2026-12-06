"""Serve Omokage in a tab of the WebUI's own server."""

import logging
import os
from contextlib import asynccontextmanager

from . import MOUNT_PATH
from .config import DATA_DIR

logger = logging.getLogger("SD-Tagger")
MODEL_DIR_OPTION = "tagger_model_dir"
ORIGINS_OPTION = "tagger_allowed_origins"


def on_app_started(demo, app):
    """Mount Omokage below WebUI's routes; its lifespan and its state belong to WebUI from here on."""
    if any(getattr(route, "path", None) == MOUNT_PATH for route in app.routes):
        logger.warning("%s is already occupied; the Tagger tab will not load", MOUNT_PATH)
        return
    from modules import shared
    from omokage import host as omokage
    from omokage.api.app import create_app

    from .settings import overrides

    settings = overrides(allowed_origins(shared))
    os.environ["OMOKAGE_MODEL_DIR"] = settings["model_dir"]
    inner = create_app(settings_path=DATA_DIR / "settings.toml", overrides=settings)
    # The tab frames Omokage, so the mount carries the CSP rule that lets it; WebUI's own middleware
    # is left alone, since by the time this runs it is built and adding to it raises.
    omokage.mount(app.router, MOUNT_PATH, inner, before=True)
    join_lifespan(app, inner)
    app.state.sd_webui_tagger = inner


def join_lifespan(app, inner):
    """Start and stop Omokage with the host.

    ``lifespan_context`` is what the router enters, and it is swapped rather than the ``lifespan``
    handler that sends the messages: the host's own start-up code runs inside it, unchanged.
    """
    from omokage import host as omokage

    original = app.router.lifespan_context

    @asynccontextmanager
    async def lifespan_context(host_app):
        if host_app is not app:
            # WebUI's other lifespans (``api_only`` among them) stay exactly as they were.
            async with original(host_app) as state:
                yield state
            return
        async with omokage.lifespan(app, inner), original(host_app) as state:
            yield state

    app.router.lifespan_context = lifespan_context


def on_ui_settings():
    from modules import shared

    section = ("sd_tagger", "Tagger (Omokage)")
    shared.opts.add_option(MODEL_DIR_OPTION, shared.OptionInfo("", "Omokage 模型目录（留空为扩展目录下的 data/models；修改后重启 WebUI）", section=section))
    shared.opts.add_option(
        ORIGINS_OPTION,
        shared.OptionInfo("", "反向代理来源，逗号分隔，例如 https://example.com/webui（修改后重启 WebUI）", section=section),
    )


def on_ui_tabs():
    import gradio as gr

    with gr.Blocks(analytics_enabled=False) as tab:
        gr.HTML(
            f"""<div id="sd-tagger-panel" data-mount="{MOUNT_PATH}/">
  <p class="tagger-status" role="status" aria-live="polite"></p>
  <iframe title="Omokage 打标签与描述" class="tagger-frame" allow="clipboard-write" hidden></iframe>
</div>"""
        )
    return [(tab, "Tagger", "sd_tagger")]


def allowed_origins(shared) -> list[str]:
    raw = shared.opts.data.get(ORIGINS_OPTION) or ""
    return [origin.strip().rstrip("/") for origin in raw.replace(",", "\n").split() if origin.strip()]
