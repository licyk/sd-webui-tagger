"""The parts of ``modules.shared`` the extension reads, and WebUI's application around the mount."""

import sys
from types import SimpleNamespace

import pytest


class Options:
    """``shared.opts``: a settings store whose values are the options' current data."""

    def __init__(self, data=None):
        self.data = data or {}

    def add_option(self, name, option):
        self.data.setdefault(name, option.value)


@pytest.fixture
def webui(tmp_path, monkeypatch):
    """A WebUI that writes its images to two folders of its own, and this extension's data folder."""
    from sd_webui_tagger import config

    outputs = tmp_path / "outputs"
    (outputs / "txt2img-images").mkdir(parents=True)
    (outputs / "img2img-images").mkdir(parents=True)
    data = tmp_path / "data"
    data.mkdir()
    monkeypatch.setattr(config, "DATA_DIR", data)
    monkeypatch.setattr(config, "MODEL_DIR", tmp_path / "models")
    shared = SimpleNamespace(
        cmd_opts=SimpleNamespace(server_name=None, listen=False, share=False, port=7860, api_auth=None),
        opts=Options(
            {
                "outdir_samples": "",
                "outdir_txt2img_samples": str(outputs / "txt2img-images"),
                "outdir_img2img_samples": str(outputs / "img2img-images"),
                "outdir_extras_samples": str(tmp_path / "missing"),
            }
        ),
    )
    return shared, SimpleNamespace(server_port=7860), outputs


@pytest.fixture
def tagger(webui, monkeypatch):
    """WebUI's application with the Tagger tab mounted on it, as ``on_app_started`` leaves it."""
    from fastapi import FastAPI
    from starlette.responses import HTMLResponse
    from starlette.routing import Route

    from sd_webui_tagger.host import mount_tagger

    shared, demo, _ = webui
    monkeypatch.setitem(sys.modules, "modules", SimpleNamespace(shared=shared))
    app = FastAPI(routes=[Route("/", lambda request: HTMLResponse("<h1>WebUI</h1>"))])
    mount_tagger(demo, app, shared)
    return app


@pytest.fixture
def tagger_model(monkeypatch, tmp_path):
    """A tagger the run API really loads: one pixel in, the colour scores its own category."""
    import onnx
    from omokage.core.models.catalog import manifest
    from onnx import TensorProto, helper

    monkeypatch.setenv("OMOKAGE_MODEL_DIR", str(tmp_path / "models"))
    model = manifest()[0]["wd-vit-v3"]
    root = model.directory()
    root.mkdir(parents=True, exist_ok=True)
    pixels = helper.make_tensor_value_info("pixels", TensorProto.FLOAT, [1, 3, 1, 1])
    scores = helper.make_tensor_value_info("scores", TensorProto.FLOAT, [1, 3])
    graph = helper.make_graph([helper.make_node("Flatten", ["pixels"], ["scores"])], "tagger", [pixels], [scores])
    onnx.save(helper.make_model(graph, opset_imports=[helper.make_opsetid("", 17)], ir_version=8), root / model.files[0])
    (root / model.files[1]).write_text("name,category\nblue,0\ngreen,0\nred,4\n", encoding="utf-8")
    return root
