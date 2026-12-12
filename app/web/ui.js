"use strict";
const $ = id => document.getElementById(id);
const key = location.hash.slice(1) || sessionStorage.getItem("key");
if (location.hash) {
  sessionStorage.setItem("key", key);
  history.replaceState(null, "", "/");
}
let prefix = navigator.platform.startsWith("Win")
  ? "powershell -NoProfile -ExecutionPolicy Bypass -File .\\bin\\pipe.ps1 " : "bash bin/pipe.sh ";
let entries, state, latest, viewingHistory = false, received;
const session = () => $("session").value;
const operation = () => $("op").value;
const add = (tag, text, parent = $("result")) => {
  const el = document.createElement(tag);
  el.textContent = text;
  parent.append(el);
  return el;
};
const json = object => JSON.stringify(object, null, 2);

async function api(action, extra = {}) {
  const reply = await fetch("/api/gui", {
    method: "POST", headers: {"Content-Type": "application/json", Authorization: "Bearer " + key},
    body: JSON.stringify({action, session: session(), ...extra})
  });
  if (!reply.ok) throw Error("接続できません。start で画面を開き直してください。");
  return reply.json();
}

function showError(error) {
  $("notice").hidden = false;
  $("notice").textContent = error.message;
}
function panel(title) {
  viewingHistory = title === "履歴";
  $("heading").textContent = title;
  $("result").replaceChildren();
}
function render(result) {
  panel(result.error ? "診断結果" : result.draft ? "入力を保存しました" : "実行結果");
  if (result.command_id) add("code", result.source + " · " + result.command_id);
  if (result.error) {
    const e = result.error;
    add("p", e.code + " — " + e.message).className = "error";
    if (e.file) add("code", e.exception + " · " + e.file + ":" + e.line + " · " + e.function);
    if (e.hint) add("p", e.hint);
    if (e.example) add("pre", json(e.example));
  }
  if (result.output !== undefined || result.draft) add("pre", json(result.output ?? result.draft));
  for (const next of result.summary?.agent_guidance?.next_actions || []) {
    add("p", next.label);
    add("code", prefix + next.cli + "\nMCP  " + next.mcp_tool + " " + JSON.stringify(next.request));
  }
}
function form(values = entries[operation()].example) {
  $("fields").replaceChildren();
  const item = entries[operation()];
  $("description").textContent = item.description;
  for (const [name, field] of Object.entries(item.inputSchema.properties)) {
    const label = add("label", field.title || name, $("fields"));
    const el = add(field.enum || field.type === "boolean" ? "select" :
      field.type === "integer" ? "input" : "textarea", "", $("fields"));
    label.htmlFor = el.id = "prop-" + name;
    if (el.tagName === "SELECT") {
      for (const option of field.enum || [true, false]) el.add(new Option(option, option));
    } else if (field.type === "integer") el.type = "number";
    el.value = values[name] ?? field.default ?? "";
  }
}
function props() {
  const fields = entries[operation()].inputSchema.properties;
  return Object.fromEntries(Object.entries(fields).map(([name, field]) => {
    const value = $("prop-" + name).value;
    return [name, field.type === "string" ? value : value === "" ? null : JSON.parse(value)];
  }));
}
function showHistory() {
  panel("履歴");
  if (!state.history.length) add("p", "まだ実行していません。");
  for (const item of state.history) {
    const button = add("button", item.source + " · " + item.operation + " · " +
      (item.error?.code || "完了") + " · " + item.command_id.slice(0, 8));
    button.onclick = () => render(item);
  }
}
async function refresh(initial = false) {
  const selected = session();
  const data = await api("state");
  if (selected !== session()) return;
  if (data.error) return render(data);
  state = data;
  const last = state.history[0];
  if (last && (initial || latest !== last.command_id)) {
    if (viewingHistory) showHistory();
    else render(last);
  }
  latest = last?.command_id;
  if (initial && state.draft && entries[state.draft.operation]) {
    $("op").value = state.draft.operation;
    form(state.draft.props);
  }
  $("status").textContent = "● 接続済み";
  if (!$("subscription").hidden) {
    const {events} = await api("inbox");
    if (session() !== selected || received === json(events)) return;
    received = json(events);
    $("inbox").replaceChildren();
    if (!events.length) add("p", "受信を待っています。単独でも実行できます。", $("inbox"));
    events.forEach((event, i) => {
      const box = add("details", "", $("inbox"));
      box.open = i === 0;
      add("summary", event.publisher + " · " + event.topic + " · #" + event.seq, box);
      add("pre", json(event.payload), box);
      const fields = entries[operation()].inputSchema.properties;
      const values = Object.entries(event.payload ?? {}).filter(([key]) => Object.hasOwn(fields, key));
      if (values.length) {
        const button = add("button", "入力欄に反映", box);
        button.onclick = () => form({...props(), ...Object.fromEntries(values)});
      }
    });
  }
}
function on(id, task, event = "click") {
  $(id).addEventListener(event, async () => {
    $("notice").hidden = true;
    $(id).disabled = true;
    try { await task(); } catch (e) { showError(e); }
    finally { $(id).disabled = false; }
  });
}
async function submit(action) {
  const request = {operation: operation(), props: props()};
  if (action === "run") request.command_id = crypto.randomUUID();
  if (action === "validate") request.props = {"/invalid": true};
  try {
    const result = await api(action, request);
    if (result.command_id) latest = result.command_id;
    render(result);
    await refresh();
  } catch (e) {
    if (!request.command_id) throw e;
    panel("実行結果が不明です");
    add("p", "再実行せず、同じ番号で照会してください。");
    add("code", prefix + "cli receipt " + request.command_id + " --session " + session());
  }
}
async function boot() {
  const config = await api("bootstrap");
  entries = config.catalog;
  if (config.name) {
    prefix += "unit " + config.name + " ";
    document.title = config.unit.title + " | Workbench";
    document.querySelector("h1").textContent = config.unit.title;
    document.querySelector(".label").textContent = "UNIT / " + config.name;
    $("welcome").hidden = true;
    $("subscription").hidden = false;
    $("topics").textContent = Object.values(config.unit.subscribe).flat().join(" · ");
  }
  for (const [id, op] of Object.entries(entries)) $("op").add(new Option(op.title + "  /  " + id, id));
  form();
  on("op", () => form(), "change");
  on("reset", () => form());
  on("run", () => submit("run"));
  on("save", () => submit("save"));
  on("invalid", () => submit("validate"));
  on("history", async () => { await refresh(); showHistory(); });
  on("draft", async () => {
    await refresh(true);
    if (!state.draft) throw Error("保存した入力がありません。");
  });
  on("session", async () => {
    if (!/^[A-Za-z0-9_.-]{1,64}$/.test(session())) {
      $("session").value = state.session;
      throw Error("共有先には半角英数字と . _ - を使います。");
    }
    panel("実行結果"); form(); await refresh(true);
  }, "change");
  on("debug", async () => {
    const report = await api("debug", {operation: operation()});
    panel("診断");
    add("code", prefix + "debug " + operation());
    for (const note of report.notes) add("p", note);
    add("pre", json(report));
  });
  for (const [id, entry] of Object.entries(entries)) {
    if (!entry.shortcut) continue;
    const button = add("button", entry.title, document.querySelector(".bar"));
    button.onclick = () => { $("op").value = id; form(); $("run").focus(); };
  }
  on("help", async () => {
    const guide = await api("guide");
    panel("CLI・MCP の使い方");
    for (const step of guide.steps) {
      add("b", step.action);
      add("code", prefix + step.cli + "\nMCP  " + (step.mcp_tool || step.mcp) +
        " " + JSON.stringify(step.request || {}));
    }
    add("p", guide.unknown_outcome);
  });
  await refresh(true);
  document.body.dataset.ready = "true";
  setInterval(() => refresh().catch(() => { $("status").textContent = "接続切れ"; }), 2000);
}
boot().catch(showError);
