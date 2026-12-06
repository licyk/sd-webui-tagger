"""Try the extension in Forge Neo's own interpreter, where FastAPI, Starlette and Gradio are pinned.

    E:/Softwares/stable-diffusion-webui-forge-neo/python/python.exe tests/smoke_forge_neo.py

Mounts on a FastAPI application the way ``on_app_started`` does and drives real requests: the page and
its assets, the socket, the status route, and a run on a one-pixel tagger.
"""

import json
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main() -> int:
    import fastapi
    import gradio
    import starlette
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from starlette.responses import HTMLResponse
    from starlette.routing import Route

    from sd_webui_tagger import config
    from sd_webui_tagger.host import mount_tagger

    work = Path(tempfile.mkdtemp(prefix="tagger-forge-neo-"))
    config.DATA_DIR = work / "data"
    config.DATA_DIR.mkdir()
    config.MODEL_DIR = work / "models"
    # The host sets this from its own setting; here it has to be set before any weight is written.
    os.environ["OMOKAGE_MODEL_DIR"] = str(config.MODEL_DIR)
    outputs = work / "outputs" / "txt2img-images"
    outputs.mkdir(parents=True)

    # A real tagger, so the run API loads weights and scores an image the way the tab does.
    import onnx
    from omokage.core.models.catalog import manifest
    from onnx import TensorProto, helper

    model = manifest()[0]["wd-vit-v3"]
    root = model.directory()
    root.mkdir(parents=True, exist_ok=True)
    pixels = helper.make_tensor_value_info("pixels", TensorProto.FLOAT, [1, 3, 1, 1])
    scores = helper.make_tensor_value_info("scores", TensorProto.FLOAT, [1, 3])
    graph = helper.make_graph([helper.make_node("Flatten", ["pixels"], ["scores"])], "tagger", [pixels], [scores])
    onnx.save(helper.make_model(graph, opset_imports=[helper.make_opsetid("", 17)], ir_version=8), root / model.files[0])
    # One row per score the graph produces, as the real tagger's CSV has.
    (root / model.files[1]).write_text("name,category\nblue,0\ngreen,0\nred,4\n", encoding="utf-8")

    shared = SimpleNamespace(
        opts=SimpleNamespace(data={"outdir_txt2img_samples": str(outputs)}),
        cmd_opts=SimpleNamespace(api_auth=None),
    )
    app = FastAPI(routes=[Route("/", lambda request: HTMLResponse("<h1>WebUI</h1>"))])
    mount_tagger(SimpleNamespace(server_port=7860), app, shared)

    with TestClient(app, base_url="http://127.0.0.1:7860", client=("127.0.0.1", 0)) as client:
        page = client.get("/sd-tagger/")
        assert page.status_code == 200 and "Omokage" in page.text, page.status_code
        assert page.headers["content-security-policy"] == "frame-ancestors 'self'"
        status = client.get("/sd-tagger/_host/status").json()
        assert status["ui_available"] and status["mount"] == "/sd-tagger/", status
        assert client.get("/sd-tagger/api/v1/meta").json()["name"] == "Omokage"
        handshake = client.get("/sd-tagger/socket.io/", params={"EIO": "4", "transport": "polling"})
        assert handshake.status_code == 200 and handshake.text.startswith('0{"sid":'), handshake.text[:80]
        assert client.get("/").text == "<h1>WebUI</h1>"

        from PIL import Image

        image = work / "red.png"
        Image.new("RGB", (224, 224), (255, 0, 0)).save(image)
        run = client.post(
            "/sd-tagger/api/v1/runs",
            files={"images": ("red.png", image.read_bytes(), "image/png")},
            data={"options": '{"model":"wd-vit-v3","device":"cpu"}'},
        ).json()
        assert run["status"] == "completed" and run["items"][0]["type"] == "item.result", run
        settings = client.get("/sd-tagger/api/v1/settings").json()
        assert str(outputs) in settings["storage_roots"], settings["storage_roots"]

    print(json.dumps({"fastapi": fastapi.__version__, "starlette": starlette.__version__, "gradio": gradio.__version__, "status": status, "run": run["items"][0].get("text")}))
    print("PASS: mounted, framed, socket, status, storage roots and a real run in Forge Neo's interpreter")
    return 0


if __name__ == "__main__":
    sys.exit(main())
