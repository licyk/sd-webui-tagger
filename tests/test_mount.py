"""The Tagger tab: Omokage mounted on WebUI's own server, at WebUI's own address."""

import re

from fastapi.testclient import TestClient


def browser(app, **kwargs):
    return TestClient(app, base_url="http://webui.test", client=("127.0.0.1", 0), **kwargs)


def test_the_tab_is_webuis_own_address(tagger):
    """The mount sits ahead of every WebUI route, so the tab's document is answered there."""
    with browser(tagger) as client:
        page = client.get("/sd-tagger/")
        assert page.status_code == 200, page.text
        assert "Omokage" in page.text
        assert page.headers["content-security-policy"] == "frame-ancestors 'self'"
        assert page.headers["cache-control"] == "no-cache"
        refs = re.findall(r'(?:src|href)="\./([^"]+)"', page.text)
        assert refs and all(client.get(f"/sd-tagger/{ref}").status_code == 200 for ref in refs)


def test_the_host_is_untouched(tagger):
    with browser(tagger) as client:
        assert client.get("/").text == "<h1>WebUI</h1>"
        assert client.get("/sd-tagger/api/v1/meta").json()["name"] == "Omokage"
        # socket.io answers below the page, and not at the server's root.
        handshake = client.get("/sd-tagger/socket.io/", params={"EIO": "4", "transport": "polling"})
        assert handshake.status_code == 200 and handshake.text.startswith('0{"sid":')
        assert client.get("/socket.io/", params={"EIO": "4", "transport": "polling"}).status_code == 404


def test_status_names_versions_and_the_mount(tagger):
    with browser(tagger) as client:
        status = client.get("/sd-tagger/_host/status")
        assert status.headers["cache-control"] == "no-store"
        body = status.json()
        assert body["mount"] == "/sd-tagger/"
        assert body["extension_version"] and body["omokage_version"]
        assert body["host"] in {"Forge", "A1111"}
        assert body["ui_available"] is True
        assert body["model_dir"]


def test_the_extension_mounts_once(tagger):
    """WebUI calls ``on_app_started`` again on a reload; the second call leaves the first mount alone."""
    from types import SimpleNamespace

    from sd_webui_tagger.host import mount_tagger

    mounts = [route for route in tagger.routes if getattr(route, "path", None) == "/sd-tagger"]
    runtime = mount_tagger(SimpleNamespace(server_port=7860), tagger, SimpleNamespace(opts=SimpleNamespace(data={})))
    assert [route for route in tagger.routes if getattr(route, "path", None) == "/sd-tagger"] == mounts
    assert runtime is tagger.state.sd_webui_tagger


def test_an_occupied_path_is_reported(tagger):
    from types import SimpleNamespace

    from sd_webui_tagger.host import mount_tagger

    other = SimpleNamespace(
        routes=[SimpleNamespace(path="/sd-tagger")],
        state=SimpleNamespace(),
        router=SimpleNamespace(routes=[]),
    )
    try:
        mount_tagger(None, other, SimpleNamespace(cmd_opts=SimpleNamespace(api_auth=None)))
    except RuntimeError as error:
        assert "already occupies /sd-tagger" in str(error)
    else:
        raise AssertionError("a second application at the same path must be refused")
