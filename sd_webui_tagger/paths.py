"""The host's own folders, read from the options WebUI already resolved."""

from pathlib import Path

OUTPUT_OPTIONS = (
    "outdir_samples",
    "outdir_txt2img_samples",
    "outdir_img2img_samples",
    "outdir_extras_samples",
    "outdir_grids",
    "outdir_txt2img_grids",
    "outdir_img2img_grids",
)


def output_dirs(shared) -> list[Path]:
    """The image folders WebUI writes to, so a dataset whose images moved can be found there.

    WebUI stores these truncated (``~/`` for the home folder), and an option left empty falls back to
    another one, so only what is set and present is taken. Browsing and interrogating a folder never
    needs them: the tab accepts any path on the server.
    """
    found: list[Path] = []
    for name in OUTPUT_OPTIONS:
        value = str(shared.opts.data.get(name) or "").strip()
        if not value:
            continue
        path = Path(value).expanduser()
        if path.is_dir() and path not in found:
            found.append(path)
    return found
