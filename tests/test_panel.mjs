import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {test} from "node:test";
import vm from "node:vm";

const script = readFileSync(new URL("../javascript/tagger.js", import.meta.url), "utf8");
const settled = () => new Promise((resolve) => setImmediate(resolve));

async function panel({mount = "/sd-tagger/", pathname = "/", overrides = {}} = {}) {
    let boot;
    let sequence = 0;
    let httpStatus = 200;
    let failure = null;
    const timers = new Map();
    const state = {ui_available: true, mount, ...overrides};
    const status = {hidden: true, textContent: ""};
    const frame = {
        hidden: true,
        hasAttribute: (name) => Object.hasOwn(frame, name),
        removeAttribute: (name) => { delete frame[name]; },
    };
    const element = {
        dataset: {mount},
        querySelector(selector) {
            if (selector === ".tagger-status") return status;
            if (selector === "iframe") return frame;
            throw new Error(`Removed interface element requested: ${selector}`);
        },
    };
    const root = {
        querySelector(selector) {
            if (selector === "#sd-tagger-panel") return element;
            if (selector === "#sd-tagger-panel button" || selector === "#sd-tagger-panel a") return null;
            return null;
        },
    };
    const urls = [];
    vm.runInNewContext(script, {
        window: {addEventListener() {}},
        document: {baseURI: `https://example.test${pathname}`, ...root, querySelector: root.querySelector},
        onUiLoaded: (fn) => { boot = fn; },
        URL,
        AbortController,
        setTimeout: (fn, delay) => { const id = ++sequence; timers.set(id, {fn, delay}); return id; },
        clearTimeout: (id) => timers.delete(id),
        fetch: async (url, options) => {
            urls.push(url.href);
            assert.equal(options.credentials, "same-origin");
            if (failure) throw failure;
            return {status: httpStatus, ok: httpStatus === 200, json: async () => ({...state})};
        },
    });
    boot();
    await settled();
    return {
        frame,
        status,
        state,
        urls,
        setResponse: (code, error = null) => { httpStatus = code; failure = error; },
        async poll() {
            const [id, timer] = [...timers].find(([, timer]) => timer.delay === 5000);
            timers.delete(id);
            await timer.fn();
        },
    };
}

test("a working tagger is shown in the frame, opening on Inspect", async () => {
    const ui = await panel();
    assert.equal(ui.frame.hidden, false);
    assert.equal(ui.frame.src, "https://example.test/sd-tagger/#/inspect");
    assert.deepEqual(ui.urls, ["https://example.test/sd-tagger/_host/status"]);
    assert.equal(ui.status.hidden, true);
    assert.equal(ui.status.textContent, "");
});

test("a WebUI under a sub-path frames the tagger below it", async () => {
    const ui = await panel({pathname: "/webui/"});
    assert.equal(ui.urls[0], "https://example.test/webui/sd-tagger/_host/status");
    assert.equal(ui.frame.src, "https://example.test/webui/sd-tagger/#/inspect");
});

test("polling does not move a frame the user navigated", async () => {
    const ui = await panel();
    ui.frame.src = "https://example.test/sd-tagger/#/history";
    await ui.poll();
    assert.equal(ui.frame.src, "https://example.test/sd-tagger/#/history");
});

test("an expired login hides the frame and recovery shows it again", async () => {
    const ui = await panel();
    ui.setResponse(401);
    await ui.poll();
    assert.equal(ui.frame.hidden, true);
    assert.equal(ui.frame.hasAttribute("src"), false);
    assert.match(ui.status.textContent, /登录已失效/);
    ui.setResponse(200);
    await ui.poll();
    assert.equal(ui.frame.hidden, false);
    assert.equal(ui.status.hidden, true);
    assert.equal(ui.frame.src, "https://example.test/sd-tagger/#/inspect");
});

test("missing assets and connection errors stay visible until recovery", async () => {
    const ui = await panel();
    ui.state.ui_available = false;
    await ui.poll();
    assert.equal(ui.frame.hidden, true);
    assert.match(ui.status.textContent, /缺少前端资源/);
    ui.setResponse(200, new Error("offline"));
    await ui.poll();
    assert.match(ui.status.textContent, /无法连接.*offline/);
    ui.setResponse(200);
    ui.state.ui_available = true;
    await ui.poll();
    assert.equal(ui.frame.hidden, false);
    assert.equal(ui.status.hidden, true);
});
