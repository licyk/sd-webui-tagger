"""What Forge Neo does: the extension mounts after WebUI is already serving."""

from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.responses import HTMLResponse
from starlette.routing import Route

from sd_webui_tagger.host import mount_tagger


def test_mounting_after_the_host_has_started(tmp_path, monkeypatch):
    """A host that has served a request has built its middleware stack, and adding to it raises.

    Forge Neo reaches ``on_app_started`` at that point, so the mount must not touch the host's
    middleware; the CSP rule that lets the tab frame Omokage travels with Omokage's own responses.
    """
    from sd_webui_tagger import config

    monkeypatch.setattr(config, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(config, "MODEL_DIR", tmp_path / "models")
    (tmp_path / "data").mkdir()
    shared = SimpleNamespace(opts=SimpleNamespace(data={}), cmd_opts=SimpleNamespace(api_auth=None))
    app = FastAPI(routes=[Route("/", lambda request: HTMLResponse("<h1>WebUI</h1>"))])
    with TestClient(app) as client:
        assert client.get("/").text == "<h1>WebUI</h1>"
        raised = None
        try:
            app.add_middleware(lambda next_app: next_app)
        except RuntimeError as exc:
            raised = exc
        assert raised is not None, "this Starlette still accepts middleware after start"

        stack = app.middleware_stack
        mount_tagger(SimpleNamespace(server_port=7860), app, shared)

        assert app.middleware_stack is stack, "the host's middleware was rebuilt"
        assert client.get("/sd-tagger/api/v1/meta").status_code == 200
        assert client.get("/sd-tagger/").headers["content-security-policy"] == "frame-ancestors 'self'"
        assert client.get("/").text == "<h1>WebUI</h1>"
