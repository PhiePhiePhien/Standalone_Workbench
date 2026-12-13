type Control = HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement;
function $(id: "session"): HTMLInputElement;
function $(id: "op"): HTMLSelectElement;
function $(id: `prop-${string}`): Control;
function $(id: string): HTMLElement;
function $(id: string): HTMLElement {
  const node = document.getElementById(id);
  if (!node) throw Error("Missing element: " + id);
  return node;
}
function element(selector: string): HTMLElement {
  const node = document.querySelector<HTMLElement>(selector);
  if (!node) throw Error("Missing element: " + selector);
  return node;
}
const key = location.hash.slice(1) || sessionStorage.getItem("key") || "";
if (location.hash) {
  sessionStorage.setItem("key", key);
  history.replaceState(null, "", "/");
}
let prefix = navigator.platform.startsWith("Win")
  ? ".\\bin\\pipe.cmd " : "bash bin/pipe.sh ";
let entries: Catalog;
let state: WorkbenchState;
let latest: string | undefined;
let received: string | undefined;
let viewingHistory = false;
const session = () => $("session").value;
const operation = () => $("op").value;
const add = <K extends keyof HTMLElementTagNameMap>(tag: K, text: string, parent = $("result")) => {
  const el = document.createElement(tag);
  if (english.has(text)) setLabel(el, text);
  else el.textContent = text;
  parent.append(el);
  return el;
};
const json = (object: unknown) => JSON.stringify(object, null, 2);

async function api<A extends keyof Replies>(action: A, extra: object = {}): Promise<Replies[A]> {
  const reply = await fetch("/api/gui", {
    method: "POST", headers: {"Content-Type": "application/json", Authorization: "Bearer " + key},
    body: JSON.stringify({action, session: session(), ...extra})
  });
  if (!reply.ok) throw Error("接続できません。start で画面を開き直してください。");
  const payload = await reply.json() as Replies[A] & {error?: Diagnostic};
  if (payload.error && !["run", "validate", "save"].includes(action)) {
    throw Error(payload.error.message);
  }
  return payload;
}

function showError(error: unknown) {
  $("notice").hidden = false;
  setLabel($("notice"), error instanceof Error ? error.message : String(error));
}
function panel(title: string) {
  viewingHistory = title === "履歴";
  setLabel($("heading"), title);
  $("result").replaceChildren();
}
function render(result: Result) {
  panel(result.error ? "診断結果" : result.draft ? "入力を保存しました" : "実行結果");
  if (result.command_id) add("code", result.source + " · " + result.command_id);
  if (result.error) {
    const e = result.error;
    const message = add("p", "");
    message.className = "error";
    setLabel(message, e.code + " — " + e.message, e.code + " — " + translate(e.message));
    if (e.file) add("code", e.exception + " · " + e.file + ":" + e.line + " · " + e.function);
    if (e.hint) add("p", e.hint);
    if (e.example) add("pre", json(e.example));
  }
  if (result.output !== undefined || result.draft) {
    showOutput(add("pre", ""), result);
  }
  for (const next of result.summary?.agent_guidance?.next_actions || []) {
    add("p", next.label);
    add("code", prefix + next.cli + "\nMCP  " + next.mcp_tool + " " + JSON.stringify(next.request));
  }
}
function form(values = entries[operation()].example) {
  $("fields").replaceChildren();
  const item = entries[operation()];
  setLabel($("description"), item.description);
  for (const [name, field] of Object.entries(item.inputSchema.properties)) {
    const label = add("label", field.title || name, $("fields"));
    const el = add(field.enum || field.type === "boolean" ? "select" :
      field.type === "integer" ? "input" : "textarea", "", $("fields"));
    label.htmlFor = el.id = "prop-" + name;
    if (el instanceof HTMLSelectElement) {
      for (const option of field.enum || [true, false]) el.add(new Option(String(option), String(option)));
    } else if (el instanceof HTMLInputElement) el.type = "number";
    el.value = String(values[name] ?? field.default ?? "");
  }
}
function props(): Props {
  const fields = entries[operation()].inputSchema.properties;
  return Object.fromEntries(Object.entries(fields).map(([name, field]) => {
    const value = $(`prop-${name}`).value;
    return [name, field.type === "string" ? value : value === "" ? null : field.type === "boolean" ? value === "true" : Number(value)];
  }));
}
function showHistory() {
  panel("履歴");
  if (!state.history.length) add("p", "まだ実行していません。");
  for (const item of state.history) {
    const button = add("button", "");
    const title = (status: string) => [item.source, item.operation, status, item.command_id.slice(0, 8)].join(" · ");
    setLabel(button, title(item.error?.code || "完了"), title(item.error?.code || "Done"));
    button.onclick = () => render(item);
  }
}
async function refresh(initial = false) {
  const selected = session();
  const data = await api("state");
  if (selected !== session()) return;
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
  setLabel($("status"), "● 接続済み");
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
      const values = Object.entries(event.payload ?? {}).filter(([key, value]) => {
        const field = fields[key];
        return field && (field.type === "integer" ? Number.isInteger(value) : typeof value === field.type);
      });
      if (values.length) {
        const button = add("button", "入力欄に反映", box);
        button.onclick = () => form({...props(), ...Object.fromEntries(values)});
      }
    });
  }
}
function on(id: string, task: () => void | Promise<void>, event = "click") {
  const control = $(id);
  if (!(control instanceof HTMLButtonElement || control instanceof HTMLInputElement ||
        control instanceof HTMLSelectElement)) throw Error("Invalid control: " + id);
  control.addEventListener(event, async () => {
    $("notice").hidden = true;
    control.disabled = true;
    try { await task(); } catch (e) { showError(e); }
    finally { control.disabled = false; }
  });
}
async function submit(action: OperationAction) {
  const request: Submission = {operation: operation(), props: props()};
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
    setLabel(element("title"), config.unit.title + " | Workbench", translate(config.unit.title) + " | Workbench");
    setLabel(element("h1"), config.unit.title);
    element(".label").textContent = "UNIT / " + config.name;
    $("welcome").hidden = true;
    $("subscription").hidden = false;
    $("topics").textContent = Object.values(config.unit.subscribe).flat().join(" · ");
  }
  for (const [id, op] of Object.entries(entries)) {
    const option = new Option("", id);
    setLabel(option, op.title + "  /  " + id, translate(op.title) + "  /  " + id);
    $("op").add(option);
  }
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
    const translated = JSON.stringify(report, (key, value) => {
      if (key === "notes") return report.notes.map(translate);
      if (key === "title" || key === "description") return translate(value);
      return value;
    }, 2);
    setLabel(add("pre", ""), json(report), translated);
  });
  for (const [id, entry] of Object.entries(entries)) {
    if (!entry.shortcut) continue;
    const button = add("button", entry.title, element(".bar"));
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
  setInterval(() => refresh().catch(() => { setLabel($("status"), "接続切れ"); }), 2000);
}
boot().catch(showError);
