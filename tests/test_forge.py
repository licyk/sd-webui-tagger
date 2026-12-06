"""What Forge Neo does: the extension mounts after WebUI is already serving."""

import sys
from types import SimpleNamespace

from fastapi.testclient import TestClient
from omokage import host as omokage
from omokage.api.app import create_app
from starlette.applications import Starlette
from starlette.responses import HTMLResponse
from starlette.routing import Route

from sd_webui_tagger.host import join_lifespan
from sd_webui_tagger.settings import overrides


def test_mounting_after_the_host_has_started(tmp_path, monkeypatch):
    """A host that has served a request has built its middleware stack, and adding to it raises.

    Forge Neo reaches ``on_app_started`` at that point, so the mount must not touch the host's
    middleware; the CSP rule that lets the tab frame Omokage travels with the mount instead.
    """
    monkeypatch.setenv("OMOKAGE_MODEL_DIR", str(tmp_path / "models"))
    monkeypatch.setitem(sys.modules, "modules", SimpleNamespace(shared=SimpleNamespace(opts=SimpleNamespace(data={}))))
    app = Starlette(routes=[Route("/", lambda request: HTMLResponse("<h1>WebUI</h1>"))])
    with TestClient(app) as client:
        assert client.get("/").text == "<h1>WebUI</h1>"
        with_raised = None
        try:
            app.add_middleware(lambda next_app: next_app)
        except RuntimeError as exc:
            with_raised = exc
        assert with_raised is not None, "this Starlette still accepts middleware after start"

        inner = create_app(settings_path=tmp_path / "settings.toml", overrides=overrides([]))
        omokage.mount(app.router, "/sd-tagger", inner, before=True)
        join_lifespan(app, inner)

        assert client.get("/sd-tagger/api/v1/meta").status_code == 200
        assert client.get("/sd-tagger/").headers["content-security-policy"] == "frame-ancestors 'self'"
        assert client.get("/").text == "<h1>WebUI</h1>"
