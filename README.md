# SD WebUI Tagger

English | [简体中文](README_zh-CN.md)

An image tagging and captioning extension for Stable Diffusion WebUI (A1111) and Forge Neo, powered by
[Omokage](https://github.com/licyk/Omokage).

The extension embeds the native Omokage workbench in the **Tagger** tab. Interrogate one image, a
selection, a pasted image or a folder on the server with any installed WD tagger, BLIP, GIT, BLIP-2 or
visual chat model; review the results; write them beside each image as caption files; and train a
captioner on what you approved, all in the same interface.

## Install

Requires Python 3.11 or newer.

### Option 1: Install through WebUI

1. Open **Extensions → Install from URL** in WebUI.
2. Enter `https://github.com/licyk/sd-webui-tagger.git` and click **Install**.
3. Fully restart WebUI. The dependency is installed automatically, and the **Tagger** tab becomes
   available.

### Option 2: Install from the command line

From the WebUI root directory (the one holding `extensions`):

```bash
git clone https://github.com/licyk/sd-webui-tagger.git extensions/sd-webui-tagger
```

Start or fully restart WebUI afterwards. Weights are downloaded on first use, into the extension's own
`data/models` folder unless a different one is set (see **Settings**).

## Usage

1. Open the **Tagger** tab. It shows the workbench on **Inspect**.
2. Drop images, paste one, pick files, or choose a folder on the server. Choose a model and start the
   run; progress and each result arrive while the model works.
3. For a folder, choose what happens to a caption that already sits beside an image: overwritten, kept,
   filled where missing, or with the new tags before or after what is there.
4. **Models** installs, imports, verifies and removes taggers and captioners and sets the device, dtype
   and attention used per engine. **History** keeps every run with its parameters and outputs.
   **Training** reviews a dataset and trains a captioner on it.

The first run of a model downloads its weights, so it takes as long as the download; later runs start
from the weights already there. A model that does not fit in video memory loads in parts, with what is
resident shown in the top bar.

## What the embedded deployment pins

The extension serves Omokage on WebUI's own server, under `/sd-tagger/`; no second HTTP server is
started. Its own settings are in **Settings → Tagger (Omokage)**:

| Setting | Meaning |
| --- | --- |
| Model directory | Where Omokage keeps its weights. Empty means `data/models` inside the extension. Fully restart WebUI after changing it. |
| Reverse proxy origins | Extra origins a browser arrives from, comma separated, for example `https://example.com/webui`, for a deployment behind a proxy. Fully restart WebUI after changing it. |

What the extension pins in Omokage's own settings:

- **Data directory.** `data/` inside the extension holds `settings.toml`, the run database, download
  history and caches. It is excluded by `.gitignore`. Models are not copied there.
- **Storage roots.** WebUI's own output folders (`outdir_txt2img_samples`, `outdir_img2img_samples`,
  `outdir_extras_samples`, and the grid folders) are added, so a dataset whose images were moved can be
  found where WebUI writes. Folders that do not exist, and options left empty, contribute nothing.
  Browsing and interrogating a folder never needs this: the tab accepts any path on the server.

Everything else, models, presets, engines and the defaults the tab applies, is edited in the tab and
written to `data/settings.toml`.

## Login and deployment

The tab is exactly as protected as the rest of WebUI. When Gradio login is enabled, the entire mount,
page, assets, API and WebSocket, checks the host session, for both Gradio 3 and 4 cookie formats. A
deployment that guards its pages with `auth_dependency` is honoured the same way. Scripts driving the
mounted API use the `--api-auth` credential, which works whether or not the interface also has a login.
A WebUI with no login serves the tab openly.

Behind a reverse proxy, both HTTP and WebSocket traffic under `/sd-tagger/` must be forwarded, and the
public address belongs in **Reverse proxy origins**.

The extension grants the same file permissions as local model management: it can read and write any
folder the WebUI process can, because that is what interrogating a folder and writing captions beside
images means. It is intended for trusted WebUI users.

## Forge Neo and A1111

Forge Neo calls `on_app_started` after the server has already served a request, when adding middleware
raises. The mount therefore inserts a route ahead of WebUI's catch-all and changes nothing else: the CSP
rule that lets the tab frame Omokage travels with Omokage's own responses, and Omokage is built on the
event loop that is already running, on the first request to the tab.

A1111 pins `fastapi==0.94.0`, which cannot read the `Annotated[T, Depends(...)]` parameters Omokage
declares. `compat.py` rewrites them while Omokage's routes are built and then removes the patch, so the
host's own routes are never affected. Forge Neo pins FastAPI 0.127, where the shim does not run at all.

## Development and validation

`scripts/tagger_setup.py` registers WebUI callbacks. `sd_webui_tagger/` adapts the host: `host.py` mounts
and describes, `auth.py` guards, `runtime.py` owns the lifespan, and `settings.py` with `paths.py` read
WebUI's configuration. `javascript/tagger.js` frames the tab. The extension never modifies host or
Omokage source files.

```bash
python -m pytest -q
python -m ruff check .
python -m ruff format --check .
node --check javascript/tagger.js
node --test tests/test_panel.mjs
```

The Python suite needs Omokage importable, either installed or through `PYTHONPATH` at its checkout. It
covers the mount, the page and its assets, the socket under the mount, a real run on a generated
one-pixel tagger, a folder run writing its caption, the pinned settings, both Gradio session formats,
`--api-auth`, mounting after the host has started, and lifecycle cleanup. No model weights are
downloaded.

Two more checks run against the interpreter WebUI uses, so Gradio and FastAPI are the pinned versions:

```bash
# <webui-python> is the Python of your WebUI installation, for example
# "<webui>/python/python.exe" on Windows or "<webui>/venv/bin/python" on Linux/macOS.

# The shipped requirements, resolved by that interpreter's pip (nothing is installed)
<webui-python> tests/smoke_install_requirements.py

# Everything except a browser, in WebUI's own interpreter
<webui-python> tests/smoke_forge_neo.py

# A real Gradio host with the tab; leave it running, then drive it from another terminal
<webui-python> tests/browser_host.py --data-dir /tmp/tagger-browser
python tests/browser_smoke.py --url http://127.0.0.1:17864
```

`install.py` evaluates each requirement's environment marker against the interpreter that installs,
then hands WebUI's `run_pip` a marker-free requirement: WebUI runs pip through a shell, which strips
the quotes a marker needs.

The browser fixture listens only on `127.0.0.1:17864`, with test credentials `smoke` / `smoke`. Set
`OMOKAGE_E2E_CHANNEL` to name an installed browser, for example `msedge`, and `TAGGER_SCREENSHOT` for
the screenshot's path.

## License

This project is licensed under [GNU GPLv3](LICENSE).
