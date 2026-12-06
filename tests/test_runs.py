"""What the tab is for, through the mount: interrogate an image, and a folder that writes captions."""

import json

from fastapi.testclient import TestClient


def browser(app):
    return TestClient(app, base_url="http://webui.test", client=("127.0.0.1", 0))


def test_a_run_reaches_its_result_through_the_mount(tagger, tagger_model, tmp_path):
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


def test_a_folder_run_writes_the_caption_beside_the_image(tagger, tagger_model, tmp_path):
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


def test_settings_live_beside_the_extension(tagger, webui):
    """Not in the home folder a standalone Omokage would use, and the host's outputs are searchable."""
    from sd_webui_tagger import config

    _, _, outputs = webui
    with browser(tagger) as client:
        settings = client.get("/sd-tagger/api/v1/settings").json()
        assert str(outputs / "txt2img-images") in settings["storage_roots"]
        assert str(outputs / "img2img-images") in settings["storage_roots"]
        # An option left empty, or naming a folder that is not there, contributes nothing.
        assert str(outputs) not in settings["storage_roots"]
        assert str(config.DATA_DIR) in settings["storage_roots"]
        response = client.patch("/sd-tagger/api/v1/settings", json={"downloads": {"write_webui_metadata": True}} if _has_downloads(client) else {"inference_jobs": 3})
        assert response.status_code == 200, response.text
        assert (config.DATA_DIR / "settings.toml").is_file()
        assert (config.DATA_DIR / "runs.sqlite3").is_file()


def _has_downloads(client) -> bool:
    return "downloads" in client.get("/sd-tagger/api/v1/settings").json()
