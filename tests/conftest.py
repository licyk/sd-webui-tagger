import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


class Options:
    def __init__(self, data=None):
        self.data = data or {}

    def add_option(self, name, option):
        self.data.setdefault(name, option.value)


@pytest.fixture
def webui(tmp_path, monkeypatch):
    """The parts of ``modules.shared`` the host reads, and the extension's data folder."""
    from sd_webui_tagger import config

    monkeypatch.setattr(config, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(config, "MODEL_DIR", tmp_path / "models")
    (tmp_path / "data").mkdir()
    shared = SimpleNamespace(
        cmd_opts=SimpleNamespace(server_name=None, listen=False, share=False, port=7860, api_auth=None, api_only=False),
        opts=Options(),
    )
    return shared, SimpleNamespace(server_port=7860)


@pytest.fixture
def tagger(webui, monkeypatch):
    """WebUI's application with the Tagger tab mounted on it, as ``on_app_started`` leaves it."""
    from starlette.applications import Starlette
    from starlette.responses import HTMLResponse
    from starlette.routing import Route

    from sd_webui_tagger.host import mount_tagger

    shared, demo = webui
    monkeypatch.setitem(sys.modules, "modules", SimpleNamespace(shared=shared, paths_internal=SimpleNamespace()))
    app = Starlette(routes=[Route("/", lambda request: HTMLResponse("<h1>WebUI</h1>"))])
    mount_tagger(demo, app, shared)
    return app


@pytest.fixture
def tmp_models(monkeypatch, tmp_path):
    """A small tagger the run API can really load: a pure colour scores for its own colour."""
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
