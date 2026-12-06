/* global gradioApp, onUiLoaded, onUiUpdate */
(() => {
    "use strict";
    let currentPanel = null;

    function boot() {
        const root = typeof gradioApp === "function" ? gradioApp() : document;
        const panel = root.querySelector("#sd-tagger-panel");
        if (!panel || panel === currentPanel) return;
        currentPanel = panel;
        const frame = panel.querySelector("iframe");
        // The tab is served by the page's own server, so its address is the page's path with the
        // mount's below it; WebUI's login travels with the request, as it does for every tab.
        const base = new URL(panel.dataset.mount.replace(/^\//, ""), new URL(document.baseURI).href + "/");
        if (!frame.hasAttribute("src")) frame.src = base.href;
    }

    if (typeof onUiLoaded === "function") onUiLoaded(boot);
    if (typeof onUiUpdate === "function") onUiUpdate(boot);
})();
