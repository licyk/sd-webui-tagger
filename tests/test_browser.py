"""The Tagger tab in a real browser: the workbench below WebUI's path, its socket, and a folder."""

import threading
import time

import pytest
import uvicorn
from PIL import Image
from playwright.sync_api import Error, expect, sync_playwright
from starlette.responses import HTMLResponse
from starlette.routing import Route


@pytest.fixture
def served(tagger, tmp_path):
    """WebUI's application on a real socket, with the Tagger mounted on it."""
    from omokage.core.net.ports import bind_first_free_port

    tagger.router.routes.append(Route("/", lambda request: HTMLResponse("<h1>WebUI</h1>")))
    socket = bind_first_free_port("127.0.0.1", 0)
    server = uvicorn.Server(uvicorn.Config(tagger, log_level="warning"))
    thread = threading.Thread(target=server.run, kwargs={"sockets": [socket]}, daemon=True)
    thread.start()
    try:
        deadline = time.monotonic() + 20
        while not server.started:
            assert thread.is_alive() and time.monotonic() < deadline, "WebUI did not start"
            time.sleep(0.05)
        yield f"http://127.0.0.1:{socket.getsockname()[1]}"
    finally:
        server.should_exit = True
        thread.join(timeout=15)
        socket.close()


def launch(playwright):
    try:
        return playwright.chromium.launch()
    except Error as error:
        pytest.skip(f"no browser to drive (python -m playwright install chromium): {str(error).splitlines()[0]}")


def choose(page, label, option):
    """Pick ``option`` from a Material select: open it, click the option its list shows."""
    page.get_by_label(label, exact=True).first.click()
    page.wait_for_timeout(250)
    page.locator("md-select-option").filter(has_text=option).last.click()
    page.wait_for_timeout(150)


def test_a_folder_is_captioned_in_the_tab(served, tmp_path):
    folder = tmp_path / "training"
    folder.mkdir()
    for name in ("one.png", "two.png"):
        Image.new("RGB", (224, 224), (255, 0, 0)).save(folder / name)
    with sync_playwright() as playwright, launch(playwright) as browser:
        page = browser.new_page(locale="en")
        page.goto(served + "/sd-tagger/#inspect")
        page.get_by_text("A folder on the server", exact=True).click()
        choose(page, "Caption files beside the images", "Replace it")
        path = page.get_by_label("Folder path", exact=True)
        path.fill(str(folder))
        path.press("Enter")
        expect(page.get_by_text("2 images in this folder")).to_be_visible(timeout=15000)
        page.get_by_role("button", name="Start interrogation").click()
        # Both results arrive, each with the caption written beside its image. The results are drawn a
        # frame after the items are stored, so the files are given a moment to appear.
        expect(page.locator(".result")).to_have_count(2, timeout=60000)
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline and not all((folder / name).is_file() for name in ("one.txt", "two.txt")):
            time.sleep(0.1)
        assert [name for name in ("one.txt", "two.txt") if (folder / name).is_file()] == ["one.txt", "two.txt"]
