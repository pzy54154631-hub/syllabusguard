const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const { webcrypto } = require("node:crypto");

const fixture = JSON.parse(fs.readFileSync(0, "utf8"));
const { workspace, session } = fixture.created;
const tick = () => new Promise(setImmediate);
class Element {
  value = "";
  childNodes = [];
  handlers = new Map();
  classList = { toggle() {} };
  addEventListener(name, fn) { this.handlers.set(name, fn); }
  dispatch(name) { return this.handlers.get(name)({ target: this, currentTarget: this, preventDefault() {} }); }
  append(node) { this.childNodes.push(node); }
  replaceChildren(...nodes) { this.childNodes = nodes; }
  set textContent(text) { this.replaceChildren(text); }
  get textContent() { return this.childNodes.map(n => typeof n === "string" ? n : n.textContent).join(""); }
  set innerHTML(_) { throw new Error("Unsafe HTML assignment"); }
  setAttribute(key, value) { this[key] = value; }
  querySelectorAll() { return []; }
  click() { if (this.download) filenames.push(this.download); }
  remove() {}
}

const nodes = new Map(), calls = [], copies = [], downloads = [], filenames = [];
function el(id) {
  if (!nodes.has(id)) nodes.set(id, new Element());
  return nodes.get(id);
}
el("lattice-table").tBodies = [new Element()];
el("offline-banner").hidden = true;
let streamController, streamMode = "sse", plan = fixture.plan, saved = false, deleted = false, turnCount = 0;
const json = (data, status = 200) => new Response(JSON.stringify(data), { status, headers: { "Content-Type": "application/json" } });
async function fetch(path, options) {
  const body = options.body && JSON.parse(options.body);
  calls.push({ path, body, options });
  switch (path) {
    case "/api/seed-excerpts": return json({ excerpts: [] });
    case "/api/glossaries?mode=en_only": return json({ glossaries: [] });
    case "/api/school-packs": return json({ school_packs: [] });
    case "/api/agent/status": return json({ configured: false });
    case "/api/agent/workflows": return json({ workflows: [] });
    case "/api/evsi/select": return json({ recommended_probe: null, feasible_actions: [] });
    case "/api/policy/parse": return json(fixture.report);
    case "/api/workspaces":
      if (options.method === "POST") { saved = true; return json(fixture.created); }
      if (!saved) throw new Error("Optional service unavailable at startup");
      return json({ workspaces: deleted ? [] : [{ ...workspace, turn_count: turnCount }] });
    case "/api/workspaces/" + workspace.workspace_id:
      if (options.method === "DELETE") { deleted = true; return json({ deleted: workspace.workspace_id }); }
      return json(fixture.reopened);
    case "/api/agent/study-plan": return json(plan);
    case "/api/agent/stream":
      if (streamMode === "404") return json({}, 404);
      if (streamMode === "json") return json({});
      return new Response(new ReadableStream({ start(controller) { streamController = controller; } }),
        { headers: { "Content-Type": "text/event-stream; charset=utf-8" } });
    case "/api/agent/turn": return json(done);
    default: throw new Error("Unexpected URL " + path);
  }
}
const frames = fixture.stream.trim().split("\n\n").map(frame => {
  const [event, data] = frame.split("\n");
  return [event.slice(7), JSON.parse(data.slice(6))];
});
const done = frames.at(-1)[1];
function count(path) { return calls.filter(c => c.path === path).length; }
function button(root, name) {
  if (root instanceof Element) {
    if (root.handlers.has("click") && root.textContent.includes(name)) return root;
    for (const child of root.childNodes) {
      const found = button(child, name);
      if (found) return found;
    }
  }
}
function send() {
  el("message-input").value = "Explain Bayes";
  return el("composer").dispatch("submit");
}

async function run() {
  const document = { getElementById: el, querySelectorAll: () => [], createElement: () => new Element(),
    createElementNS: () => new Element(), createTextNode: String, body: new Element() };
  const storage = { getItem: () => null, setItem() {} };
  vm.runInNewContext(fs.readFileSync("web/app.js", "utf8"), {
    document, Node: Element, fetch, localStorage: storage, sessionStorage: storage, crypto: webcrypto,
    location: { protocol: "http:", hash: "" }, URLSearchParams, ReadableStream, TextDecoder, Blob,
    navigator: { clipboard: { writeText: async text => copies.push(text) } }, setTimeout: setImmediate,
    URL: { createObjectURL(blob) { downloads.push(blob); return "blob:plan"; }, revokeObjectURL() {} }, confirm: () => true,
  });
  await tick();
  el("workspace-drawer").open = true;
  await el("workspace-drawer").dispatch("toggle");
  await tick();
  assert.equal(count("/api/workspaces"), 1);
  assert.equal(el("offline-banner").hidden, true);
  for (const [id, key] of Object.entries({ "syllabus-text": "syllabus_text", "course-id": "course_id",
    "institution-id": "institution_id", "assessment-id": "assessment_id", "assessment-type": "assessment_type" })) {
    el(id).value = workspace[key];
  }
  el("source-confirmed").checked = true;
  await el("workspace-save").dispatch("click");
  const created = calls.find(c => c.path === "/api/workspaces" && c.body).body;
  assert.equal(created.title, workspace.course_id);
  for (const key of ["course_id", "institution_id", "assessment_id", "assessment_type", "syllabus_text", "source_confirmed",
    "language_mode", "ui_language"]) assert.equal(created[key], workspace[key]);
  assert.ok(el("workspace-active").textContent.includes(workspace.title));
  assert.equal(el("planner-days").childNodes.length, 14);
  assert.equal(el("planner-days").value, "5");

  const sending = send();
  await tick();
  const log = el("chat-log");
  const expectedText = "已核验 <sample>";
  let deltaText = "";
  for (const [event, data] of frames) {
    if (event === "delta") { if (!deltaText) data.text += expectedText; deltaText += data.text; }
    if (event === "done") {
      turnCount++;
      Object.assign(data.telemetry, { elapsed_ms: 12, retry_count: 1 });
    }
    const priorChips = log.childNodes[0].childNodes.find(node => node.className === "execution-tools")?.childNodes.length;
    const frame = Buffer.from(`event: ${event}\r\ndata: ${JSON.stringify(data)}\r\n\r\n`);
    // Split an actual UTF-8 code point in the middle of a data line.
    const pos = frame.includes(Buffer.from("已")) ? frame.indexOf(Buffer.from("已")) + 1 : 3;
    streamController.enqueue(frame.subarray(0, pos));
    await tick();
    streamController.enqueue(frame.subarray(pos));
    await tick();
    if (event === "plan") assert.match(log.textContent, /Run permitted tools/);
    if (event === "policy_check") assert.match(log.textContent, /Allow/i);
    if (event === "tool_call" || event === "tool_result") {
      const tools = log.childNodes[0].childNodes.find(node => node.className === "execution-tools");
      assert.equal(tools.childNodes.length, priorChips + 1);
      assert.ok(tools.childNodes.at(-1).textContent.trim());
      if (event === "tool_result") assert.ok(tools.childNodes.at(-1).textContent.includes(" · "));
    }
    if (event === "critic") {
      assert.equal(data.criteria.length, 4);
      assert.ok(JSON.stringify(log.childNodes).includes("critic-scorecard"));
    }
    if (event === "delta") assert.ok(log.textContent.includes(deltaText));
    if (event === "artifact") assert.ok(el("artifact-body").textContent.includes(data.title));
  }
  streamController.close();
  await sending;
  assert.equal(log.childNodes.length, 1);
  assert.match(log.textContent, /Offline · 12 ms · \d+ tools · 1 retry/);
  assert.match(el("workspace-list").textContent, /1 turn/);
  assert.equal(count("/api/agent/turn"), 0);

  el("planner-goal").value = "Review concepts";
  el("planner-notes").value = "Bayes, price elasticity, mutex";
  el("planner-days").value = "3";
  await el("planner-form").dispatch("submit");
  const result = el("planner-result");
  for (const c of plan.detected_concepts) {
    assert.ok(result.textContent.includes(c.en_term));
    assert.ok(result.textContent.includes("Priority " + c.priority));
    assert.ok(result.textContent.includes(Math.round(c.mastery_prior * 100) + "%"));
  }
  for (const d of plan.schedule) {
    assert.ok(result.textContent.includes(d.office_hours_question));
    for (const q of d.socratic_checkpoints) assert.ok(result.textContent.includes(q));
  }
  await el("planner-copy").dispatch("click");
  el("planner-download").dispatch("click");
  assert.deepEqual(copies, [plan.markdown]);
  assert.equal(await downloads[0].text(), plan.markdown);
  assert.deepEqual(filenames, ["study-plan.md"]);
  for (const path of ["/api/agent/study-plan", "/api/agent/stream"]) {
    const body = calls.find(c => c.path === path).body;
    assert.equal(body.session_id, session.session_id);
    assert.equal(body.workspace_id, workspace.workspace_id);
    if (path === "/api/agent/study-plan") {
      assert.equal(body.notes_text, el("planner-notes").value);
      assert.equal(body.goal, el("planner-goal").value);
      assert.equal(body.days, 3);
      assert.equal(body.discipline, workspace.discipline);
    }
  }
  plan = fixture.gated;
  await el("planner-form").dispatch("submit");
  assert.match(result.textContent, /Withheld by policy/);
  assert.doesNotMatch(result.textContent, /BKT mastery prior \d+%/);
  el("syllabus-text").value = "";
  const workflowCalls = count("/api/agent/workflows");
  await button(el("workspace-list"), "Load").dispatch("click");
  assert.equal(el("syllabus-text").value, workspace.syllabus_text);
  assert.ok(el("chat-log").textContent.includes(done.response));
  assert.ok(el("artifact-body").textContent.includes(done.study_artifact.markdown));
  assert.ok(count("/api/agent/workflows") > workflowCalls);
  await button(el("planner-saved"), "3 days").dispatch("click");
  assert.ok(result.textContent.includes(fixture.plan.schedule[0].office_hours_question));

  for (const mode of ["404", "json"]) {
    streamMode = mode;
    Object.assign(done.telemetry, { mode: mode === "404" ? "live" : "offline_fallback", retry_count: 0 });
    await send();
    assert.equal(calls.filter(c => c.path === "/api/agent/turn").at(-1).body.workspace_id, workspace.workspace_id);
    assert.match(log.childNodes.at(-1).textContent, mode === "404" ? /Live · 12 ms/ : /Fallback · 12 ms/);
    assert.doesNotMatch(log.childNodes.at(-1).textContent, /retries|retry/);
  }
  assert.equal(count("/api/agent/turn"), 2);
  streamMode = "sse";
  const interrupted = send();
  await tick();
  streamController.close();
  await interrupted;
  assert.match(log.textContent, /stream ended/);
  assert.equal(count("/api/agent/turn"), 2);
  await button(el("workspace-list"), "Delete").dispatch("click");
  assert.equal(el("workspace-list").childNodes.length, 0);
  assert.equal(el("workspace-active").hidden, true);
  assert.equal(el("learn-content").hidden, true);
}
run().catch(e => { console.error(e); process.exitCode = 1; });
