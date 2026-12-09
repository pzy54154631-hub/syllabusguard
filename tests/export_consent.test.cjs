const assert = require("node:assert/strict");
const { webcrypto } = require("node:crypto");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const app = fs.readFileSync(path.join(__dirname, "../web/app.js"), "utf8");

// Run the zero-build SPA and dispatch its real change and release handlers.
class Element {
  childNodes = [];
  selected = [];
  listeners = new Map();
  classList = { toggle() {} };
  addEventListener(name, handler) { this.listeners.set(name, handler); }
  dispatch(name) { return this.listeners.get(name)({ target: this, currentTarget: this }); }
  append(child) { this.childNodes.push(child); }
  replaceChildren(...children) { this.childNodes = children; }
  querySelectorAll() { return this.selected.map(value => ({ value })); }
  setAttribute(name, value) { this[name] = value; }
  click() {}
  remove() {}
}

function browser(storage = new Map(), crypto = webcrypto) {
  const elements = new Map();
  function element(id) {
    if (!elements.has(id)) elements.set(id, new Element());
    return elements.get(id);
  }
  const requests = [], downloads = [], copies = [];
  function fetch(url, options) {
    return new Promise(resolve => {
      const body = JSON.parse(options.body);
      const reply = (data, ok = true) => resolve({ ok, json: async () => data });
      requests.push({ url, body, reply, preview: () => reply({ handoff: body, boundary: { never_exported: [] } }) });
    });
  }
  const document = {
    body: new Element(), getElementById: element, querySelectorAll: () => [],
    createElement: () => new Element(), createTextNode: String,
  };
  vm.runInNewContext(app, {
    crypto, localStorage: { getItem: k => storage.get(k), setItem: (k, v) => storage.set(k, v) },
    document, Node: Element, location: { protocol: "file:" }, fetch, Blob,
    URL: { createObjectURL(blob) { downloads.push(blob); return "blob:test"; } },
    navigator: { clipboard: { writeText: async text => copies.push(JSON.parse(text)) } }, setTimeout() {},
  });
  return { element, requests, downloads, copies };
}

test("pending and stale previews cannot release withdrawn preferences", async () => {
  const { element, requests, downloads, copies } = browser();
  const overlay = element("export-overlay"), download = element("export-download"), copy = element("export-copy");
  const roles = element("export-roles"), concepts = element("export-concepts");
  overlay.checked = true;
  roles.selected = ["data_scientist"];
  concepts.selected = ["rank_nullity", "p_value"];
  element("export-ui-language").value = "en-US";
  const initial = overlay.dispatch("change");
  requests[0].preview();
  await initial;
  assert.equal(download.disabled, false);

  const stale = roles.dispatch("change");
  roles.selected = [];
  overlay.checked = false;
  concepts.selected = ["p_value"];
  const latest = concepts.dispatch("change");
  assert.equal(download.disabled, true);
  assert.equal(copy.disabled, true);
  // Exercise cached-payload guards even if a click is dispatched programmatically.
  download.dispatch("click");
  copy.dispatch("click");
  assert.equal(downloads.length + copies.length, 0);
  requests[2].preview();
  await latest;
  requests[1].preview();
  await stale;
  download.dispatch("click");
  copy.dispatch("click");
  const expected = { concept_ids: ["p_value"], ui_language: "en-US", bilingual_mode: "en_only" };
  assert.deepEqual(JSON.parse(await downloads[0].text()), expected);
  assert.deepEqual(copies, [expected]);
  assert.deepEqual(JSON.parse(element("export-preview").textContent), expected);
});

test("consented imported language and mode reach the next handoff", async () => {
  const { element, requests } = browser();
  const file = element("profile-file");
  file.files = [{ text: async () => "{}" }];
  const importing = file.dispatch("change");
  await new Promise(setImmediate);
  requests[0].reply({ presentation_preferences_applied: true, ui_language: "zh-CN", bilingual_mode: "en_only" });
  await importing;
  assert.equal(element("export-ui-language").value, "zh-CN");
  assert.equal(requests[1].body.ui_language, "zh-CN");
  assert.equal(requests[1].body.bilingual_mode, "en_only");
  requests[1].preview();
  file.files = [{ text: async () => "{private malformed content" }];
  await file.dispatch("change");
  assert.equal(element("profile-status").textContent, "Not a valid TransferFit profile export — Invalid profile JSON.");
});

test("learner identity persists per browser including without randomUUID", () => {
  const storage = new Map(), other = new Map(), key = "syllabusguard.learner_id";
  browser(storage);
  const first = storage.get(key);
  browser(storage);
  assert.ok(first);
  assert.equal(storage.get(key), first);
  browser(other, { getRandomValues: array => webcrypto.getRandomValues(array) });
  assert.match(other.get(key), /^[a-f0-9]{32}$/);
  assert.notEqual(other.get(key), first);
});
