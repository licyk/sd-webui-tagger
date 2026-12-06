"""Optional browser fixture: a real Gradio host with the Tagger tab, no Stable Diffusion imported.

Run it with the interpreter WebUI uses, so Gradio is the version the tab is written against:

    E:/Softwares/stable-diffusion-webui-forge-neo/python/python.exe tests/browser_host.py

Then, in another terminal, ``python tests/browser_smoke.py``. It binds only to localhost, and the only
login is smoke / smoke.
"""

import argparse
import sys
import time
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main() -> int:
    import gradio as gr

    from sd_webui_tagger import config
    from sd_webui_tagger.host import mount_tagger, on_ui_tabs

    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--port", type=int, default=17864)
    args = parser.parse_args()
    config.DATA_DIR = args.data_dir / "extension" / "data"
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    config.MODEL_DIR = args.data_dir / "models"
    shared = SimpleNamespace(opts=SimpleNamespace(data={}), cmd_opts=SimpleNamespace(api_auth=None))

    hooks = """
window.gradioApp = () => document.querySelector('gradio-app')?.shadowRoot || document;
const callbacks = [];
window.onUiLoaded = window.onUiUpdate = (callback) => callbacks.push(callback);
function observe() {
    new MutationObserver(() => callbacks.forEach((callback) => callback())).observe(document.body, {subtree: true, childList: true});
    callbacks.forEach((callback) => callback());
}
if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', observe);
else setTimeout(observe, 0);
"""
    head = "<script>" + hooks + (ROOT / "javascript/tagger.js").read_text(encoding="utf-8") + "</script>"
    # Built before the host's page, as WebUI builds it at import time: a Blocks defined inside another
    # Blocks is not the layout WebUI gets.
    tab = on_ui_tabs()[0][0]
    with gr.Blocks(head=head, css=(ROOT / "style.css").read_text(encoding="utf-8"), analytics_enabled=False) as demo:
        with gr.Tab("Tagger"):
            tab.render()
        gr.Markdown("A host page beside the tab.")

    app, _local, _share = demo.launch(server_name="127.0.0.1", server_port=args.port, auth=("smoke", "smoke"), prevent_thread_lock=True)
    runtime = mount_tagger(demo, app, shared)
    print(f"READY http://127.0.0.1:{args.port}", flush=True)
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        demo.close()
        runtime.unload()
        assert runtime.task is None or runtime.task.done()
        print("lifespan stopped", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
