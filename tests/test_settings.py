"""What the extension pins in Omokage's settings, and where it keeps its data."""

from pathlib import Path

from sd_webui_tagger import config
from sd_webui_tagger.settings import deployment


def test_reverse_proxy_origins_are_read_as_a_list(webui):
    shared, _demo, _ = webui
    shared.opts.data["tagger_allowed_origins"] = "https://example.com/webui/, https://other.example\n"
    settings, _weights = deployment(shared)
    assert settings["allowed_origins"] == ["https://example.com/webui", "https://other.example"]


def test_the_model_folder_follows_the_setting_then_the_extension(webui, tmp_path):
    shared, _demo, _ = webui
    _, weights = deployment(shared)
    assert weights == config.MODEL_DIR
    shared.opts.data["tagger_model_dir"] = str(tmp_path / "shared-weights")
    _, weights = deployment(shared)
    assert weights == tmp_path / "shared-weights"


def test_only_folders_that_are_there_become_storage_roots(webui):
    shared, _demo, outputs = webui
    settings, _weights = deployment(shared)
    roots = {Path(root) for root in settings["storage_roots"]}
    assert outputs / "txt2img-images" in roots
    assert outputs / "img2img-images" in roots
    assert outputs not in roots


def test_a_shared_folder_is_listed_once(webui, monkeypatch):
    shared, _demo, outputs = webui
    shared.opts.data["outdir_samples"] = str(outputs / "txt2img-images")
    settings, _weights = deployment(shared)
    assert len(settings["storage_roots"]) == len(set(settings["storage_roots"]))
