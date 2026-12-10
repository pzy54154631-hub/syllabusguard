const assert = require("node:assert/strict");
const { webcrypto } = require("node:crypto");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const app = fs.readFileSync(path.join(__dirname, "../web/app.js"), "utf8");

// Run the zero-build SPA and dispatch its real change and release handlers.
class Element {
  value = "";
  childNodes = [];
  selected = [];
  listeners = new Map();
  classList = { toggle() {} };
  addEventListener(name, handler) { this.listeners.set(name, handler); }
  dispatch(name) { return this.listeners.get(name)({ target: this, currentTarget: this, preventDefault() {} }); }
  append(child) { this.childNodes.push(child); }
  replaceChildren(...children) { this.childNodes = children; }
  querySelectorAll() { return this.selected.map(value => ({ value })); }
  setAttribute(name, value) { this[name] = value; }
  click() {}
  remove() {}
  showModal() { this.open = true; }
  close() { this.open = false; this.listeners.get("close")?.(); }
}

function browser(storage = new Map(), crypto = webcrypto, online = false, tabStorage = new Map()) {
  const elements = new Map();
  function element(id) {
    if (!elements.has(id)) {
      elements.set(id, new Element());
      if (id === "lattice-table") elements.get(id).tBodies = [new Element()];
    }
    return elements.get(id);
  }
  const requests = [], downloads = [], copies = [];
  function fetch(url, options) {
    if (!options.body) {
      const data = {
        "/api/seed-excerpts": { excerpts: [{ excerpt_id: "preset", text: "Preset source", course_id: "Demo",
          demo_assessment_id: "hw1", demo_assessment_type: "homework" }] },
        "/api/glossaries?mode=en_only": { glossaries: [{ domain: "statistics", entries: [{ id: "p_value" }] }] },
        "/api/school-packs": { school_packs: [] },
        "/api/agent/status": { configured: false, model: null, host: null },
      }[url];
      assert.ok(data, url);
      return Promise.resolve({ ok: true, json: async () => data });
    }
    return new Promise((resolve, reject) => {
      const body = JSON.parse(options.body);
      const reply = (data, status = 200) => resolve({ ok: status < 400, status, json: async () => data });
      requests.push({ url, body, reply, headers: options.headers, offline: () => reject(new TypeError("Failed to fetch")),
        preview: () => reply({ handoff: body, boundary: { never_exported: [] } }) });
    });
  }
  const document = {
    body: new Element(), getElementById: element,
    querySelectorAll: selector => selector === ".demo-trigger" ? [element("demo-trigger")] : [],
    createElement: () => new Element(), createElementNS: () => new Element(), createTextNode: String,
  };
  vm.runInNewContext(app, {
    crypto, localStorage: { getItem: k => storage.get(k), setItem: (k, v) => storage.set(k, v) },
    sessionStorage: { getItem: k => tabStorage.get(k), setItem: (k, v) => tabStorage.set(k, v) },
    document, Node: Element, location: { protocol: online ? "http:" : "file:", hash: "" }, fetch, Blob, URLSearchParams, btoa,
    URL: { createObjectURL(blob) { downloads.push(blob); return "blob:test"; }, revokeObjectURL() {} },
    navigator: { clipboard: { writeText: async text => copies.push(JSON.parse(text)) } }, setTimeout: setImmediate,
  });
  async function next(url, sessionId) {
    let request;
    for (let i = 0; i < 8 && !request; i++) {
      await new Promise(setImmediate);
      request = requests.find(r => !r.seen && r.url === url && (!sessionId || r.body.session_id === sessionId));
    }
    assert.ok(request, `Expected ${url} among ${requests.filter(r => !r.seen).map(r => r.url)}`);
    request.seen = true;
    return request;
  }
  return { element, requests, downloads, copies, next };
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
  const storage = new Map();
  const { element, requests } = browser(storage);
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
  // The imported interface language now drives the page chrome and is kept for the next visit.
  assert.equal(element("profile-status").textContent, "不是有效的 TransferFit 档案导出文件：档案 JSON 格式无效。");
  assert.equal(storage.get("syllabusguard.ui_language"), "zh-CN");
  assert.equal(storage.get("syllabusguard.language_mode"), "en_only");
  assert.equal(browser(storage).element("export-ui-language").value, "zh-CN");
});

test("only a rejected profile is called an invalid export", async () => {
  const { element, requests } = browser();
  const file = element("profile-file"), status = element("profile-status");
  const prefix = "Not a valid TransferFit profile export — ";
  async function attempt(text, settle) {
    file.files = [{ text: async () => text }];
    const importing = file.dispatch("change");
    await new Promise(setImmediate);
    if (settle) settle(requests.at(-1));
    await importing;
    return status.textContent;
  }
  assert.equal(await attempt("{private malformed content"), prefix + "Invalid profile JSON.");
  assert.equal(requests.length, 0);
  const refused = await attempt("{}", r => r.reply({ detail: [{ loc: ["body", "gpa"], type: "extra_forbidden" }] }, 422));
  assert.equal(refused, prefix + "gpa: extra_forbidden");
  assert.equal(await attempt("{}", r => r.reply({ detail: "Unknown session" }, 404)), prefix + "Unknown session");
  // A failing or unreachable server is not the reader's file being wrong.
  assert.equal(await attempt("{}", r => r.reply(null, 503)), "The server reported an error. Try again.");
  assert.equal(await attempt("{}", r => r.offline()), "The local server is not reachable.");
  assert.equal(element("offline-banner").hidden, false);
  assert.equal(requests.length, 4);
});

test("interface language, theme and concept language are stored separately", () => {
  const storage = new Map([["syllabusguard.ui_language", "zh-CN"], ["syllabusguard.theme", "dark"]]);
  const { element } = browser(storage);
  assert.equal(element("export-ui-language").value, "zh-CN");
  assert.equal(element("export-mode").textContent, "仅英文");
  assert.equal(storage.get("syllabusguard.language_mode"), undefined);
  assert.equal(storage.get("syllabusguard.theme"), "dark");
  // Unknown stored values fall back to English and never reach a handoff.
  const odd = browser(new Map([["syllabusguard.ui_language", "fr-FR"], ["syllabusguard.theme", "sepia"]]));
  assert.equal(odd.element("export-ui-language").value, "en-US");
  assert.equal(odd.element("export-mode").textContent, "EN Only");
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

const tick = () => new Promise(setImmediate);
async function classroom() {
  const b = browser(new Map(), webcrypto, true);
  await tick();
  return b;
}
function edit(b, text) {
  b.element("syllabus-text").value = text;
  b.element("syllabus-text").dispatch("input");
}
function report(name) {
  return { policy: { course_id: name, evidence: [] }, assessment: {}, evidence_states: [], actions: [],
    abstaining_actions: [], clarification_drafts: [], source_confirmed: true };
}
const ledger = { pending_obligations: [], disclosed_solution_components: [] };
const session = id => ({ session_id: id, state: ledger, component_catalog: [], assistance_stage: 0 });
const card = term => ({ term, glossary: {}, withheld_by_policy: [] });
const probe = { recommended_probe: null, feasible_actions: [] };
const turn = message => ({ state: ledger, decision: "allow", cited_evidence: [], components: [], obligations: [],
  response: "Tutor", request_text: message, assistance_stage: 1 });
function receipt(id) {
  return { verifier_status: "no_turns_checked", markdown: id, json: JSON.stringify({ id }),
    receipt: { turns: [], intercepted_attempts: [], pending_obligations: [], policy_evidence: [], auxiliary_releases: [],
      created_at: "2026-01-01T00:00:00Z", assessment_id: id, policy_version: "hash" } };
}
async function acceptPolicy(b, id, features = {}) {
  (await b.next("/api/policy/parse")).reply(report(id));
  const opening = await b.next("/api/session");
  opening.reply({ ...session(id), ...features });
  (await b.next("/api/concept-card")).reply(card(id));
  (await b.next("/api/evsi/select", id)).reply(probe);
  await tick();
  return opening.body;
}
async function active(b, id) {
  edit(b, id);
  const loading = b.element("parse-button").dispatch("click");
  await acceptPolicy(b, id);
  await loading;
}
async function freshReceipt(b, id) {
  const generating = b.element("receipt-button").dispatch("click");
  const request = await b.next("/api/disclosure/receipt");
  assert.equal(request.body.session_id, id);
  request.reply(receipt(id));
  await generating;
  assert.equal(b.element("receipt-json-copy").disabled, false);
}

test("agent credentials stay in tab storage and only accompany provider requests", async () => {
  const storage = new Map(), tab = new Map();
  const b = browser(storage, webcrypto, true, tab);
  await tick();
  b.element("agent-settings").dispatch("click");
  b.element("agent-provider").value = "Ollama";
  b.element("agent-provider").dispatch("change");
  b.element("agent-key").value = "tab-secret";
  const probing = b.element("agent-test").dispatch("click");
  const probeRequest = await b.next("/api/agent/test-connection");
  assert.equal(probeRequest.headers["X-LLM-API-Key"], "tab-secret");
  assert.deepEqual(probeRequest.body, {});
  probeRequest.reply({ ok: true, latency_ms: 12 });
  await probing;
  b.element("agent-save").dispatch("click");
  assert.equal(JSON.parse(tab.get("syllabusguard.llm.session.v1")).key, "tab-secret");
  assert.ok(!JSON.stringify([...storage]).includes("tab-secret"));
  assert.equal(b.element("agent-key").value, "");
  edit(b, "classroom");
  const loading = b.element("parse-button").dispatch("click");
  await acceptPolicy(b, "active", { agent_endpoint: "/api/agent/turn" });
  await loading;
  for (const message of ["Explain Bayes", "Explain the prior"]) {
    b.element("message-input").value = message;
    const sending = b.element("composer").dispatch("submit");
    const sent = await b.next("/api/agent/turn");
    assert.equal(sent.headers["X-LLM-Model"], "llama3.2");
    assert.equal(sent.headers["X-LLM-API-Key"], "tab-secret");
    assert.equal(sent.body.history.length, message === "Explain Bayes" ? 0 : 2);
    sent.reply({ ...turn(message), verification_status: "verified_llm", tool_trace: [] });
    await sending;
  }
  const unrelated = b.requests.filter(r => !r.url.startsWith("/api/agent/"));
  assert.ok(unrelated.every(r => !r.headers["X-LLM-API-Key"]));
  b.element("agent-settings").dispatch("click");
  b.element("agent-provider").value = "offline";
  b.element("agent-provider").dispatch("change");
  b.element("agent-save").dispatch("click");
  assert.ok(!tab.get("syllabusguard.llm.session.v1").includes("tab-secret"));
});

test("a session switch accepts its first send and ignores the old turn's completion", async () => {
  const b = await classroom();
  await active(b, "old");
  const send = message => {
    b.element("message-input").value = message;
    return b.element("composer").dispatch("submit");
  };
  const first = send("old question");
  const oldRequest = await b.next("/api/session/turn", "old");
  await active(b, "new");
  const second = send("new question");
  const newRequest = await b.next("/api/session/turn", "new");
  oldRequest.reply(turn("old question"));
  await first;
  assert.equal(b.element("chat-log").childNodes.length, 0);
  await send("duplicate while pending");
  assert.equal(b.requests.filter(r => r.url === "/api/session/turn").length, 2);
  newRequest.reply(turn("new question"));
  await second;
  assert.equal(b.element("chat-log").childNodes.length, 1);
});

test("hosted presets fill their endpoint and model, and invalid headers stay in the dialog", async () => {
  const tab = new Map();
  const b = browser(new Map(), webcrypto, true, tab);
  await tick();
  b.element("agent-settings").dispatch("click");
  for (const [preset, url, model] of [
    ["DeepSeek", "https://api.deepseek.com", "deepseek-flash"],
    ["Qwen", "https://dashscope.aliyuncs.com/compatible-mode/v1", "qwen-plus"],
    ["Moonshot", "https://api.moonshot.cn/v1", "moonshot-v1-8k"],
    ["Zhipu", "https://open.bigmodel.cn/api/paas/v4", "glm-4-plus"],
  ]) {
    b.element("agent-provider").value = preset;
    b.element("agent-provider").dispatch("change");
    assert.equal(b.element("agent-url").value, url);
    assert.equal(b.element("agent-model").value, model);
  }
  b.element("offline-banner").hidden = true;
  for (const [field, value] of [["agent-key", "私钥"], ["agent-key", "line\nbreak"], ["agent-model", "模型"]]) {
    const previous = b.element(field).value;
    b.element(field).value = value;
    for (const button of ["agent-test", "agent-save"]) {
      await b.element(button).dispatch("click");
      assert.match(b.element("agent-feedback").textContent, /printable ASCII/);
    }
    b.element(field).value = previous;
  }
  assert.equal(b.element("agent-modal").open, true);
  assert.equal(tab.size, 0);
  assert.ok(b.requests.every(r => r.url !== "/api/agent/test-connection"));
  assert.equal(b.element("offline-banner").hidden, true);
});

test("an oversized provider reply displays the same reviewed turn that the server recorded", async () => {
  const b = await classroom();
  edit(b, "policy");
  const loading = b.element("parse-button").dispatch("click");
  await acceptPolicy(b, "active", { agent_endpoint: "/api/agent/turn" });
  await loading;
  b.element("message-input").value = "Explain Bayes";
  const sending = b.element("composer").dispatch("submit");
  const request = await b.next("/api/agent/turn");
  request.reply({ detail: "Provider response exceeded the size limit.", turn: {
    ...turn("Explain Bayes"), session_id: "active", verification_status: "provider_response_too_large",
    llm_draft_intercepted: true, tool_trace: [],
  } }, 502);
  await sending;
  assert.equal(b.element("message-input").value, "");
  assert.match(JSON.stringify(b.element("chat-log").childNodes), /Provider reply exceeded 256 KiB/);
});

test("demo turns and receipt stay with their throwaway session across a real policy switch", async () => {
  const b = await classroom();
  await active(b, "original");
  await freshReceipt(b, "original");
  const running = b.element("demo-trigger").dispatch("click");
  const demo = await b.next("/api/session");
  assert.match(demo.body.learner_id, /^demo-/);
  assert.equal(b.element("syllabus-text").value, "original");
  assert.equal(b.element("receipt-json-copy").disabled, false);
  demo.reply(session("demo"));
  const first = await b.next("/api/session/turn");
  await active(b, "replacement");
  await freshReceipt(b, "replacement");
  for (let i = 0; i < 3; i++) {
    const request = i === 0 ? first : await b.next("/api/session/turn");
    assert.equal(request.body.session_id, "demo");
    request.reply(turn(request.body.message));
    await tick();
  }
  const generated = await b.next("/api/disclosure/receipt");
  assert.equal(generated.body.session_id, "demo");
  generated.reply(receipt("demo"));
  await running;
  assert.ok(b.element("demo-output").childNodes.length);
  assert.equal(b.element("syllabus-text").value, "replacement");
  assert.equal(b.element("chat-log").childNodes.length, 0);
  b.element("receipt-json-copy").dispatch("click");
  assert.deepEqual(b.copies, [{ id: "replacement" }]);
});

test("six synthetic check-ins have their own learner, session and chart", async () => {
  const b = await classroom();
  await active(b, "real");
  const previousPlot = b.element("trajectory-plot").childNodes;
  const previousProbe = b.element("probe-result").childNodes;
  const running = b.element("diagnose-demo").dispatch("click");
  const create = await b.next("/api/session");
  assert.match(create.body.learner_id, /^synth-demo-/);
  create.reply(session("synthetic"));
  for (let i = 0; i < 6; i++) {
    await tick();
    const request = await b.next("/api/learner/diagnose");
    assert.equal(request.body.session_id, "synthetic");
    assert.equal(request.body.event.learner_id, create.body.learner_id);
    assert.equal(request.body.event.sequence, i);
    request.reply({ bkt: { p_correct_before: 0.5, mastery: 0.6 }, pfa: { p_correct_before: 0.5 } });
  }
  await running;
  assert.ok(b.element("synthetic-output").childNodes.length);
  assert.equal(b.element("trajectory-plot").childNodes, previousPlot);
  assert.equal(b.element("probe-result").childNodes, previousProbe);
  assert.equal(b.requests.filter(r => r.url === "/api/evsi/select").length, 1);
  const manual = b.element("diagnose-correct").dispatch("click");
  const request = await b.next("/api/learner/diagnose");
  assert.equal(request.body.session_id, "real");
  assert.equal(request.body.event.sequence, 0);
  assert.notEqual(request.body.event.learner_id, create.body.learner_id);
  request.offline();
  await manual;
});

test("preset, confirmation and textarea changes supersede pending parses, sessions and cards", async () => {
  const b = await classroom();
  edit(b, "first");
  const old = b.element("parse-button").dispatch("click");
  const delayed = await b.next("/api/policy/parse");
  b.element("excerpt-select").value = "preset";
  b.element("excerpt-select").dispatch("change");
  await acceptPolicy(b, "preset");
  delayed.reply(report("stale parse"));
  await old;
  assert.equal(b.element("card-heading").textContent, "preset");
  assert.equal(b.requests.filter(r => r.url === "/api/session").length, 1);

  edit(b, "second");
  const loading = b.element("parse-button").dispatch("click");
  (await b.next("/api/policy/parse")).reply(report("second"));
  const opening = await b.next("/api/session");
  b.element("source-confirmed").checked = true;
  b.element("source-confirmed").dispatch("change");
  opening.reply(session("stale session"));
  await loading;
  assert.equal(b.element("learn-content").hidden, true);
  const latest = b.element("parse-button").dispatch("click");
  (await b.next("/api/policy/parse")).reply(report("second"));
  (await b.next("/api/session")).reply(session("second"));
  const oldCard = await b.next("/api/concept-card");
  (await b.next("/api/evsi/select")).reply(probe);
  edit(b, "third");
  oldCard.reply(card("stale card"));
  await latest;
  assert.notEqual(b.element("card-heading").textContent, "stale card");
});

test("upload references survive confirmation and are withdrawn on the first edit", async () => {
  const b = await classroom();
  const file = b.element("syllabus-file");
  file.files = [{ name: "course.pdf", size: 12, arrayBuffer: async () => new ArrayBuffer(12) }];
  const stale = file.dispatch("change");
  const delayed = await b.next("/api/policy/parse-file");
  edit(b, "replacement");
  const uploaded = { upload_id: "opaque", extracted_text: "original", file: { name: "course.pdf", page_count: 2,
    characters: 8 }, pages: [{ offset: 0 }, { offset: 4 }] };
  delayed.reply(uploaded);
  await stale;
  assert.equal(b.element("syllabus-text").value, "replacement");
  assert.equal(b.requests.filter(r => r.url === "/api/policy/parse").length, 0);
  const upload = file.dispatch("change");
  (await b.next("/api/policy/parse-file")).reply(uploaded);
  assert.equal((await acceptPolicy(b, "preview")).upload_id, "opaque");
  await upload;
  b.element("source-confirmed").checked = true;
  b.element("source-confirmed").dispatch("change");
  const confirmed = b.element("parse-button").dispatch("click");
  const body = await acceptPolicy(b, "confirmed");
  assert.equal(body.upload_id, "opaque");
  assert.equal(body.source_confirmed, true);
  await confirmed;
  edit(b, "changed");
  edit(b, "original");
  const parsed = b.element("parse-button").dispatch("click");
  const request = await b.next("/api/policy/parse");
  assert.deepEqual(request.body, { text: "original", source_confirmed: false });
  request.offline();
  await parsed;
});

test("receipt exports follow the session and revision for turns, cards and coaching", async () => {
  const b = await classroom();
  await active(b, "real");
  await freshReceipt(b, "real");
  b.element("concept-select").dispatch("change");
  assert.equal(b.element("receipt-md").disabled, true);
  b.element("receipt-json-copy").dispatch("click");
  assert.equal(b.copies.length, 0);
  (await b.next("/api/concept-card")).reply(card("updated"));
  await tick();
  assert.equal(b.element("receipt-json-copy").disabled, true);
  for (const kind of ["turn", "card", "coach"]) {
    const generating = b.element("receipt-button").dispatch("click");
    const delayed = await b.next("/api/disclosure/receipt");
    let release;
    if (kind === "turn") {
      b.element("message-input").value = "question";
      release = b.element("composer").dispatch("submit");
      (await b.next("/api/session/turn")).reply(turn("question"));
    } else if (kind === "card") {
      b.element("concept-select").dispatch("change");
      (await b.next("/api/concept-card")).reply(card("refreshed"));
    } else {
      b.element("coach-question").value = "Office hours?";
      release = b.element("coach-form").dispatch("submit");
      (await b.next("/api/office-hours/coach")).reply({ coached_question: "Question", placeholders_remaining: [] });
    }
    assert.equal(b.element("receipt-button").disabled, true);
    delayed.reply(receipt("stale"));
    await Promise.all([generating, release]);
    await tick();
    for (const id of ["receipt-md", "receipt-json", "receipt-md-copy", "receipt-json-copy"]) {
      assert.equal(b.element(id).disabled, true);
      b.element(id).dispatch("click");
    }
    assert.equal(b.downloads.length + b.copies.length, 0);
    await freshReceipt(b, "real");
  }
  const old = b.element("receipt-button").dispatch("click");
  const pending = await b.next("/api/disclosure/receipt");
  await active(b, "new");
  await freshReceipt(b, "new");
  pending.reply(receipt("real"));
  await old;
  b.element("receipt-json-copy").dispatch("click");
  assert.deepEqual(b.copies, [{ id: "new" }]);
});

test("PMRC deck navigation, targeting, exports and in-flight concept changes", async () => {
  const b = await classroom();
  await active(b, "slides");
  const packet = (revision, concept = "p_value") => ({
    deck: { revision, concept_id: concept, title: concept, slides: ["problem", "mechanism", "results", "conclusion"]
      .map((stage, i) => ({ stage, title: stage, core_message: "Reviewed", bullets: ["Check the assumption"],
        speaker_notes: "Pause " + i, source_verified: true, cognitive_load: "low" })) },
    marp_markdown: "Marp v" + revision, beamer_latex: "Beamer v" + revision,
  });
  const opening = b.element("deck-view").dispatch("click");
  const generating = await b.next("/api/agent/slides/generate", "slides");
  assert.equal(generating.body.concept_id, "p_value");
  generating.reply(packet(1));
  await opening;
  b.element("deck-next").dispatch("click");
  assert.equal(b.element("deck-note-text").textContent, "Pause 1");
  b.element("deck-instruction").value = "simplify slide 4";
  const editing = b.element("deck-editor").dispatch("submit");
  const request = await b.next("/api/agent/slides/refine", "slides");
  assert.equal(request.body.slide_index, null);
  assert.equal(request.body.deck.revision, 1);
  request.reply({ ...packet(2), refinement_summary: { status: "offline", slides: [4] } });
  await editing;
  assert.equal(b.element("deck-note-text").textContent, "Pause 3");
  b.element("deck-md").dispatch("click");
  b.element("deck-tex").dispatch("click");
  assert.deepEqual(await Promise.all(b.downloads.map(blob => blob.text())), ["Marp v2", "Beamer v2"]);

  b.element("deck-instruction").value = "add a checkpoint";
  const stale = b.element("deck-editor").dispatch("submit");
  const old = await b.next("/api/agent/slides/refine", "slides");
  assert.equal(old.body.slide_index, 4);
  b.element("concept-select").value = "rk";
  b.element("concept-select").dispatch("change");
  const latest = await b.next("/api/agent/slides/generate", "slides");
  assert.equal(latest.body.concept_id, "rk");
  latest.reply(packet(1, "rk"));
  await tick();
  old.reply({ ...packet(3), refinement_summary: { status: "offline", slides: [4] } });
  await stale;
  assert.equal(b.element("deck-note-text").textContent, "Pause 0");
  b.element("deck-md").dispatch("click");
  assert.equal(await b.downloads.at(-1).text(), "Marp v1");
});
