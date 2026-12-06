"""Serve Omokage in a tab of the WebUI's own server."""

import logging
import os
import sys
from pathlib import Path

from starlette.responses import JSONResponse
from starlette.routing import Mount, Route

from . import MOUNT_PATH, VERSION, config
from .auth import HostAuth
from .compat import annotated_parameters
from .config import LOGGER_NAME
from .runtime import MountedRuntime
from .settings import MODEL_DIR_OPTION, ORIGINS_OPTION, deployment

logger = logging.getLogger(LOGGER_NAME)


def is_forge(loaded) -> bool:
    return "modules_forge.main_entry" in loaded or "modules_forge.shared" in loaded


def workbench_available() -> bool:
    """Whether the installed Omokage ships the workbench, which the tab shows and the API serves."""
    from omokage import __file__ as package

    return (Path(package).resolve().parent / "webui" / "dist" / "index.html").is_file()


class Framed:
    """Let the WebUI page frame Omokage even when a reverse proxy adds ``X-Frame-Options: DENY``.

    Browsers ignore ``X-Frame-Options`` when a response carries a CSP ``frame-ancestors`` directive,
    and a separate CSP only adds restrictions, so any policy the proxy or Omokage sends still applies.
    It wraps the mount rather than the host: by the time Forge Neo reaches ``on_app_started`` the
    host's middleware stack is built, and adding to it raises.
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


def create_factory(shared, loaded=None):
    loaded = sys.modules if loaded is None else loaded

    def factory():
        # Omokage declares its routes when its API modules are imported, and does so with parameters
        # A1111's pinned FastAPI cannot read; Forge Neo's FastAPI reads them as they are.
        with annotated_parameters():
            from omokage.api.app import create_app
            from omokage.core.version import current_version

        settings, weights = deployment(shared)
        # Where the taggers, captioners and VLM weights live: beside the extension unless an operator
        # pointed them at a folder shared with other tools.
        os.environ["OMOKAGE_MODEL_DIR"] = str(weights)
        # The extension's data directory, not the home folder a standalone Omokage would use.
        app = create_app(config.DATA_DIR, settings_path=config.DATA_DIR / "settings.toml", overrides=settings)

        async def status(_request):
            return JSONResponse(
                {
                    "extension_version": VERSION,
                    "omokage_version": current_version(),
                    "host": "Forge" if is_forge(loaded) else "A1111",
                    "mount": f"{MOUNT_PATH}/",
                    "ui_available": workbench_available(),
                    "model_dir": str(weights),
                },
                headers={"Cache-Control": "no-store"},
            )

        # Ahead of the workbench's catch-all mount, which answers every other address.
        app.router.routes.insert(0, Route("/_host/status", status, methods=["GET"]))
        return app

    return factory


def mount_tagger(demo, app, shared):
    """Put Omokage at ``MOUNT_PATH`` on the host's server, once, however often WebUI starts it."""
    existing = getattr(app.state, "sd_webui_tagger", None)
    if existing is not None:
        return existing
    if any(getattr(route, "path", None) == MOUNT_PATH for route in app.routes):
        raise RuntimeError(f"Another application already occupies {MOUNT_PATH}")
    runtime = MountedRuntime(create_factory(shared), name="sd-webui-tagger")
    guarded = HostAuth(runtime, app, api_only=demo is None, api_auth=getattr(shared.cmd_opts, "api_auth", None))
    # Insert ahead of the host's catch-all, and never touch the host's middleware: Forge Neo reaches
    # ``on_app_started`` only after the first request, when adding middleware raises.
    app.router.routes.insert(0, Mount(MOUNT_PATH, Framed(guarded), name="sd-webui-tagger"))
    # On the router: FastAPI 0.165 dropped the application's own ``add_event_handler``.
    app.router.add_event_handler("shutdown", runtime.shutdown)
    app.state.sd_webui_tagger = runtime
    return runtime


def on_ui_settings():
    from modules import shared

    section = ("sd_tagger", "Tagger (Omokage)")
    shared.opts.add_option(
        MODEL_DIR_OPTION,
        shared.OptionInfo("", "模型目录（留空为扩展目录下的 data/models；修改后重启 WebUI）", section=section),
    )
    shared.opts.add_option(
        ORIGINS_OPTION,
        shared.OptionInfo("", "反向代理外部地址，逗号分隔，例如 https://example.com/webui（修改后重启 WebUI）", section=section),
    )


def on_ui_tabs():
    import gradio as gr

    with gr.Blocks(analytics_enabled=False) as tab:
        gr.HTML(
            f"""<div id="sd-tagger-panel" data-mount="{MOUNT_PATH}/">
  <p class="tagger-status" role="status" aria-live="polite" hidden></p>
  <iframe title="Omokage 打标签与描述" class="tagger-frame" allow="clipboard-write" hidden></iframe>
</div>"""
        )
    return [(tab, "Tagger", "sd_tagger")]
