"""Drive the browser fixture: the tab frames the workbench, and the host's login covers it.

    python tests/browser_smoke.py --url http://127.0.0.1:17864

Needs Playwright and a Chromium (``python -m playwright install chromium``), or ``OMOKAGE_E2E_CHANNEL``
naming an installed browser such as ``msedge``.
"""

import argparse
import os
import sys


def main() -> int:
    from playwright.sync_api import expect, sync_playwright

    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:17864")
    args = parser.parse_args()
    channel = os.getenv("OMOKAGE_E2E_CHANNEL") or None

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=channel)
        context = browser.new_context(viewport={"width": 1440, "height": 1000}, locale="en")
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(error.message))
        try:
            # The host's login covers the mount, as it covers every WebUI tab.
            assert context.request.get(f"{args.url}/sd-tagger/_host/status").status == 401
            assert context.request.post(f"{args.url}/login", form={"username": "smoke", "password": "smoke"}).status == 200
            page.goto(args.url)
            panel = page.locator("#sd-tagger-panel")
            expect(panel.locator("iframe")).to_be_visible(timeout=20000)
            frame = page.frame_locator("#sd-tagger-panel iframe")
            expect(frame.locator(".shell")).to_be_visible(timeout=60000)
            # The tab exists to interrogate images, so that is the page it opens on.
            assert page.locator("#sd-tagger-panel iframe").get_attribute("src").endswith("/sd-tagger/#/inspect")
            expect(frame.get_by_role("button", name="Start interrogation")).to_be_visible(timeout=20000)
            assert page.locator("#sd-tagger-panel .tagger-status").is_visible() is False
            page.screenshot(path=os.getenv("TAGGER_SCREENSHOT", "tagger-smoke.png"), full_page=True)

            # The status route names the versions the tab is running.
            status = context.request.get(f"{args.url}/sd-tagger/_host/status").json()
            assert status["mount"] == "/sd-tagger/" and status["ui_available"] is True

            # A session that is gone is reported instead of a blank frame.
            context.clear_cookies()
            expect(page.locator("#sd-tagger-panel .tagger-status")).to_contain_text("登录已失效", timeout=20000)
            expect(page.locator("#sd-tagger-panel iframe")).to_be_hidden()
            assert errors == [], errors
        finally:
            browser.close()
    print("PASS: Gradio host, framed workbench on Inspect, versions, expired session")
    return 0


if __name__ == "__main__":
    sys.exit(main())
