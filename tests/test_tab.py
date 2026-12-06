"""The tab itself, and the settings the host shows for it."""

import sys
from html.parser import HTMLParser
from types import SimpleNamespace

from sd_webui_tagger.host import on_ui_settings, on_ui_tabs


class Elements(HTMLParser):
    def __init__(self):
        super().__init__()
        self.items = []

    def handle_starttag(self, tag, attrs):
        self.items.append((tag, dict(attrs)))


def test_the_tab_is_only_the_embedded_tagger(monkeypatch):
    html = []

    class Blocks:
        def __init__(self, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

    monkeypatch.setitem(sys.modules, "gradio", SimpleNamespace(Blocks=Blocks, HTML=html.append))
    tabs = on_ui_tabs()
    assert tabs[0][1:] == ("Tagger", "sd_tagger")
    elements = Elements()
    elements.feed(html[0])
    assert not any(tag in {"button", "a", "details"} for tag, _ in elements.items)
    frame = next(attrs for tag, attrs in elements.items if tag == "iframe")
    assert frame["title"] == "Omokage 打标签与描述"
    assert frame["allow"] == "clipboard-write"
    panel = next(attrs for tag, attrs in elements.items if attrs.get("id") == "sd-tagger-panel")
    assert panel["data-mount"] == "/sd-tagger/"
    # A reason to look at the tab is only shown when there is one.
    status = next(attrs for _, attrs in elements.items if attrs.get("class") == "tagger-status")
    assert status["role"] == "status" and "hidden" in status


def test_the_settings_are_ours(monkeypatch):
    from sd_webui_tagger import settings

    options = SimpleNamespace(data={})
    added = {}

    class OptionInfo:
        def __init__(self, value, label, section=None):
            self.value, self.label, self.section = value, label, section

    shared = SimpleNamespace(opts=SimpleNamespace(data=options.data, add_option=lambda name, option: added.update({name: option})), OptionInfo=OptionInfo)
    monkeypatch.setitem(sys.modules, "modules", SimpleNamespace(shared=shared))
    on_ui_settings()
    assert set(added) == {settings.MODEL_DIR_OPTION, settings.ORIGINS_OPTION}
    assert all(added[name].section == ("sd_tagger", "Tagger (Omokage)") for name in added)
    assert added[settings.MODEL_DIR_OPTION].value == ""
