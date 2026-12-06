# SD WebUI Tagger

[简体中文](README_zh-CN.md)

Interrogate images from inside Stable Diffusion WebUI (A1111 and Forge), powered by
[Omokage](https://github.com/licyk/Omokage).

The **Tagger** tab serves Omokage's own workbench on WebUI's server: tag with the WD taggers, caption
with BLIP, GIT, BLIP-2, a visual chat model or an sd-scripts checkpoint; interrogate one image, a
selection, a pasted image or a folder on the server; review each result; and write it beside the image
as a caption file.

- **The same server, the same login.** Omokage is mounted below WebUI's routes (`/sd-tagger/`), so it
  needs no second port and WebUI's own authentication covers it, including its socket and its static
  files. A reverse proxy that already forwards WebUI forwards this too.
- **One Omokage per WebUI process.** Its lifecycle is joined to WebUI's: the job scheduler, the
  configuration watcher and the socket start and stop with the server.
- **WebUI-sized work.** A folder on the server can be interrogated as a whole, its captions written
  where they belong (replace, keep, fill what is empty, before or after what is there), which is what a
  WebUI user already has: a folder of training images.

## Install

Python 3.11 or newer, the same interpreter WebUI runs.

```bash
cd stable-diffusion-webui/extensions
git clone https://github.com/licyk/sd-webui-tagger.git sd-webui-tagger
```

Restart WebUI. `install.py` installs [Omokage](https://pypi.org/project/omokage/) into that
interpreter on the next start; the tab appears once it has.

## Use

Open the **Tagger** tab. It is Omokage's workbench, at `/sd-tagger/` under WebUI's own address.

- **Models**: the taggers need `omokage[tags]`'s ONNX Runtime; the caption models need its torch extra.
  A model downloads when it is chosen; the files live in `data/models/` beside this extension.
- **Images**: upload or paste them, or name a folder **of the machine WebUI runs on**. The run then
  reads every image in it, with each caption written beside its own image.
- **Results**: stream in as the model works; the footer shows the run, and History keeps every one of
  them, with its parameters and outputs.

WebUI model lists are not involved: this extension does not load models into WebUI, and it never
touches the Stable Diffusion models it is served beside.

## Settings

**Settings → Tagger (Omokage)**:

| Setting | What it does |
| --- | --- |
| Model directory | Where Omokage keeps its model library; empty uses `data/models/` in the extension. Restart WebUI after changing it. |
| Proxy origins | Extra origins a browser may arrive from, for a reverse proxy that rewrites `Origin` (`https://example.com`). Restart WebUI after changing it. |

`OMOKAGE_MODEL_DIR` set in WebUI's environment wins over the setting's default.

## How it is served

`omokage.host` mounts the application at WebUI's root (`before=True`, ahead of any catch-all), with
Omokage's lifespan joined to WebUI's. The API, the socket and the workbench all answer below
`/sd-tagger/`; the workbench derives its own base URL from the address its script was loaded from, so
WebUI's sub-path and a proxy prefix need no configuration.

Extension data — settings, the database, downloaded models — is in `data/`, excluded by `.gitignore`.
Omokage's own settings are edited in the tab, not in WebUI's settings page; `data/settings.toml`
holds them.

## Development

```bash
uv venv .venv --python 3.11
uv pip install --python .venv/bin/python -e ../Omokage pytest ruff ty
.venv/bin/python -m pytest -q
.venv/bin/python -m ruff check . && .venv/bin/python -m ruff format --check .
.venv/bin/python -m ty check          # reads ../Omokage (see pyproject.toml)
node --check javascript/tagger.js
```

The checked-in tests drive the real mount: the real workbench, a real run on a real (tiny) ONNX
tagger, and a folder whose caption is really written.

## Licence

[GPL-3.0-only](LICENSE).
