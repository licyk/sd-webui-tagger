/* global gradioApp, onUiLoaded, onUiUpdate */
(() => {
    "use strict";
    let currentPanel = null;
    let dispose = () => {};

    /**
     * The tab's address: the page's own folder with the mount's below it, so a WebUI served under a
     * reverse-proxy sub-path frames the extension there too.
     */
    function mountUrl(panel) {
        const mount = (panel.dataset.mount || "/sd-tagger/").replace(/^\/+/, "");
        const here = new URL(document.baseURI);
        const folder = here.pathname.replace(/[^/]*$/, "");
        return new URL(folder + mount, here.origin);
    }

    function boot() {
        const root = typeof gradioApp === "function" ? gradioApp() : document;
        const panel = root.querySelector("#sd-tagger-panel");
        if (!panel || panel === currentPanel) return;
        dispose();
        currentPanel = panel;
        const status = panel.querySelector(".tagger-status");
        const frame = panel.querySelector("iframe");
        const base = mountUrl(panel);
        let stopped = false;
        let timer;

        const message = (text = "") => {
            status.textContent = text;
            status.hidden = !text;
        };

        async function poll() {
            if (stopped) return;
            const controller = new AbortController();
            const timeout = setTimeout(() => controller.abort(), 20000);
            try {
                const response = await fetch(new URL("_host/status", base), {credentials: "same-origin", cache: "no-store", signal: controller.signal});
                if (stopped) return;
                if (response.status === 401) {
                    frame.hidden = true;
                    frame.removeAttribute("src");
                    message("WebUI 登录已失效，请刷新整个页面并重新登录。");
                    return;
                }
                if (!response.ok) throw new Error(`HTTP ${response.status}`);
                const latest = await response.json();
                if (stopped) return;
                if (!latest.ui_available) {
                    frame.hidden = true;
                    message("Omokage 缺少前端资源，请安装包含 webui/dist 的发行包；源码安装需先构建前端。");
                    return;
                }
                if (!frame.hasAttribute("src")) {
                    // The tab exists to interrogate images, so it opens there rather than wherever
                    // this browser last left the workbench.
                    frame.src = new URL("#/inspect", base).href;
                }
                frame.hidden = false;
                message();
            } catch (error) {
                if (!stopped) message(`无法连接 Omokage（${error.message}），正在重试；启动错误请查看 WebUI 控制台。`);
            } finally {
                clearTimeout(timeout);
                if (!stopped) timer = setTimeout(poll, 5000);
            }
        }

        dispose = () => {
            stopped = true;
            clearTimeout(timer);
        };
        poll();
    }

    if (typeof onUiLoaded === "function") onUiLoaded(boot);
    if (typeof onUiUpdate === "function") onUiUpdate(boot);
    window.addEventListener("pagehide", () => dispose());
    window.addEventListener("pageshow", (event) => {
        if (event.persisted) {
            currentPanel = null;
            boot();
        }
    });
})();
