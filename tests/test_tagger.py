"""The Tagger tab: Omokage mounted on WebUI's own server, and one Omokage for the whole process."""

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
        refs = re.findall(r'(?:src|href)="\./([^"]+)"', page.text)
        assert refs and all(client.get(f"/sd-tagger/{ref}").status_code == 200 for ref in refs)
        # The host's own pages are untouched.
        assert client.get("/").text == "<h1>WebUI</h1>"
        assert client.get("/sd-tagger/api/v1/meta").json()["name"] == "Omokage"
        # The workbench connects to socket.io's own path below the page, which this mount answers.
        handshake = client.get("/sd-tagger/socket.io/", params={"EIO": "4", "transport": "polling"})
        assert handshake.status_code == 200 and handshake.text.startswith('0{"sid":')
        assert client.get("/socket.io/", params={"EIO": "4", "transport": "polling"}).status_code == 404


def test_a_run_reaches_its_result_through_the_mount(tagger, tmp_models, tmp_path):
    """A real run on a real tagger, below the mount: one application, one application's models."""
    from PIL import Image

    image = tmp_path / "red.png"
    Image.new("RGB", (224, 224), (255, 0, 0)).save(image)
    with browser(tagger) as client:
        run = client.post(
            "/sd-tagger/api/v1/runs",
            files={"images": ("red.png", image.read_bytes(), "image/png")},
            data={"options": '{"model":"wd-vit-v3","device":"cpu"}'},
        ).json()
        assert run["status"] == "completed" and run["items"][0]["type"] == "item.result", run


def test_a_folder_run_writes_the_caption_beside_the_image(tagger, tmp_models, tmp_path):
    """What the tab is for: a folder on the server, each caption written where it belongs."""
    import json

    from PIL import Image

    folder = tmp_path / "photos"
    folder.mkdir()
    Image.new("RGB", (224, 224), (0, 0, 255)).save(folder / "blue.png")
    with browser(tagger) as client:
        listed = client.get("/sd-tagger/api/v1/storage/folder", params={"path": str(folder)}).json()
        assert [row["name"] for row in listed["images"]] == ["blue.png"]
        preview = client.get("/sd-tagger/api/v1/storage/image", params={"path": listed["images"][0]["path"]})
        assert preview.status_code == 200 and preview.headers["content-type"] == "image/png"
        run = client.post(
            "/sd-tagger/api/v1/runs",
            files={"source": (None, json.dumps({"folder": str(folder)}))},
            data={"options": '{"model":"wd-vit-v3","device":"cpu"}', "save": "overwrite"},
        ).json()
        assert run["status"] == "completed" and run["items"][0]["write_status"] == "saved", run
        assert (folder / "blue.txt").is_file()


def test_the_extension_mounts_once(tagger):
    """WebUI calls ``on_app_started`` again on a reload; the second call leaves the first mount alone."""
    from types import SimpleNamespace

    from sd_webui_tagger.host import mount_tagger

    mounts = [route for route in tagger.routes if getattr(route, "path", None) == "/sd-tagger"]
    mount_tagger(SimpleNamespace(server_port=7860), tagger, SimpleNamespace(opts=SimpleNamespace(data={})))
    assert [route for route in tagger.routes if getattr(route, "path", None) == "/sd-tagger"] == mounts
