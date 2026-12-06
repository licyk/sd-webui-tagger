"""Serve Omokage in a tab of the WebUI's own server."""

import logging
import os
import sys

from starlette.responses import JSONResponse
from starlette.routing import Mount, Route

from . import MOUNT_PATH, VERSION
from .compat import annotated_parameters
from .config import DATA_DIR
from .runtime import MountedRuntime

logger = logging.getLogger("SD-Tagger")
MODEL_DIR_OPTION = "tagger_model_dir"
ORIGINS_OPTION = "tagger_allowed_origins"


def is_forge(loaded) -> bool:
    return "modules_forge.main_entry" in loaded or "modules_forge.shared" in loaded


class Framed:
    """Let the WebUI page frame Omokage even when a reverse proxy adds ``X-Frame-Options: DENY``.

    Browsers ignore ``X-Frame-Options`` when a response carries a CSP ``frame-ancestors`` directive,
    and a separate CSP header only adds restrictions, so any policy the proxy or Omokage sends still
    applies. It wraps the mount, never the host: see ``mount_tagger``.
    """

    header = (b"content-security-policy", b"frame-ancestors 'self'")

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_with_header(message):
            if message["type"] == "http.response.start":
                message = {**message, "headers": [*message.get("headers", []), self.header]}
            await send(message)

        await self.app(scope, receive, send_with_header)


def overrides(shared) -> dict:
    """Omokage's model library and storage, and the proxy origins a browser arrives from."""
    from .settings import overrides as settings_overrides

    return settings_overrides(allowed_origins(shared))


def allowed_origins(shared) -> list[str]:
    raw = shared.opts.data.get(ORIGINS_OPTION) or ""
    return [origin.strip().rstrip("/") for origin in raw.replace(",", "\n").split() if origin.strip()]


def create_factory(shared, loaded=None):
    loaded = sys.modules if loaded is None else loaded

    def factory():
        # Omokage declares its routes when the API modules are imported, and does so with parameters
        # A1111's pinned FastAPI cannot read.
        with annotated_parameters():
            from omokage.api.app import create_app
            from omokage.version import VERSION as OMOKAGE_VERSION

        settings = overrides(shared)
        os.environ["OMOKAGE_MODEL_DIR"] = settings["model_dir"]
        app = create_app(settings_path=DATA_DIR / "settings.toml", overrides=settings)

        async def status(_request):
            return JSONResponse(
                {"extension_version": VERSION, "omokage_version": OMOKAGE_VERSION, "host": "Forge" if is_forge(loaded) else "A1111"}, headers={"Cache-Control": "no-store"}
            )

        app.router.routes.insert(0, Route("/_host/status", status, methods=["GET"]))
        return app

    return factory


def mount_tagger(demo, app, shared):
    existing = getattr(app.state, "sd_webui_tagger", None)
    if existing is not None:
        return existing
    if any(getattr(route, "path", None) == MOUNT_PATH for route in app.routes):
        raise RuntimeError(f"Another application already occupies {MOUNT_PATH}")
    runtime = MountedRuntime(create_factory(shared), name="sd-webui-tagger")
    # Insert ahead of the host's catch-all, and never touch the host's middleware: Forge Neo reaches
    # ``on_app_started`` only after the first request, when adding middleware raises.
    app.router.routes.insert(0, Mount(MOUNT_PATH, Framed(runtime), name="sd-webui-tagger"))
    app.state.sd_webui_tagger = runtime
    return runtime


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
