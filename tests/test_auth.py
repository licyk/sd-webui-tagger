"""The tab is as protected as the rest of WebUI."""

import base64
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from starlette.responses import JSONResponse
from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from sd_webui_tagger.auth import HostAuth


async def content(scope, receive, send):
    await JSONResponse({"ok": True})(scope, receive, send)


def client_for(parent, **kwargs):
    app = FastAPI()
    app.mount("/tagger", HostAuth(content, parent, **kwargs))
    return TestClient(app)


@pytest.mark.parametrize("cookie_id", [None, "forge-session"])
def test_gradio_3_and_4_sessions_protect_pages_assets_api_and_sockets(cookie_id):
    parent = SimpleNamespace(auth={"user": "pass"}, tokens={"valid": "user"}, cookie_id=cookie_id)
    with client_for(parent) as client:
        for path in ("/", "/assets/app.js", "/api/v1/meta", "/_host/status", "/socket.io/?transport=polling"):
            assert client.get("/tagger" + path).status_code == 401
        with pytest.raises(WebSocketDisconnect) as closed, client.websocket_connect("/tagger/socket.io/"):
            pass
        assert closed.value.code == 1008
        suffix = f"-{cookie_id}" if cookie_id else ""
        for name in ("access-token", "access-token-unsecure"):
            client.cookies.clear()
            client.cookies.set(name + suffix, "valid")
            assert client.get("/tagger/").status_code == 200
        parent.tokens.clear()
        assert client.get("/tagger/").status_code == 401


def test_a_forge_session_cookie_without_its_id_is_not_a_session():
    parent = SimpleNamespace(auth={}, tokens={"valid": "user"}, cookie_id="forge")
    with client_for(parent) as client:
        client.cookies.set("access-token", "valid")
        assert client.get("/tagger/").status_code == 401


@pytest.mark.parametrize("asynchronous", [False, True])
def test_an_external_auth_dependency(asynchronous):
    def dependency(request):
        return "user" if request.headers.get("x-session") == "valid" else None

    async def async_dependency(request):
        return dependency(request)

    parent = SimpleNamespace(auth_dependency=async_dependency if asynchronous else dependency)
    with client_for(parent) as client:
        assert client.get("/tagger/").status_code == 401
        assert client.get("/tagger/", headers={"x-session": "valid"}).status_code == 200


def test_api_auth_credential_works_beside_a_gui_login():
    """A script driving the mounted API uses ``--api-auth``; a browser uses its Gradio session."""
    parent = SimpleNamespace(auth={}, tokens={}, cookie_id=None)
    credential = "Basic " + base64.b64encode(b"user:pass:with-colon").decode()
    with client_for(parent, api_auth="user:pass:with-colon") as client:
        assert client.get("/tagger/").status_code == 401
        assert client.get("/tagger/", headers={"Authorization": "Basic !bad"}).status_code == 401
        assert client.get("/tagger/", headers={"Authorization": credential}).status_code == 200


def test_a_host_with_no_login_serves_the_tab_openly():
    with client_for(SimpleNamespace()) as client:
        assert client.get("/tagger/").status_code == 200


def test_an_api_only_deployment_asks_for_the_credential():
    with client_for(SimpleNamespace(), api_only=True, api_auth="user:pass") as client:
        denied = client.get("/tagger/")
        assert denied.status_code == 401
        assert denied.headers["www-authenticate"] == 'Basic realm="Omokage"'
