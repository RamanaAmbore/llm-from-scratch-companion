import { renderClaude } from "/static/claude.js";
const $ = (s) => document.querySelector(s);
const OFFLINE = "Cannot reach the dashboard. It may have been stopped or restarted. Reload this page, or run ./start.sh again.";
const api = async (path, opts) => {
  let r;
  try { r = await fetch(path, opts); } catch { throw new Error(OFFLINE); }
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || r.statusText);
  return r.json();
};

function row(ok, text, hint) {
  const d = document.createElement("div");
  d.className = "h-item " + (ok ? "ok" : "bad");
  d.append(text);
  if (!ok && hint) { const s = document.createElement("span"); s.className = "fix"; s.textContent = hint; d.append(s); }
  return d;
}

async function loadInfo() {
  const info = await api("/api/setup/info");
  const checks = $("#checks");
  checks.replaceChildren(
    Object.assign(document.createElement("h3"), { textContent: "What I found on this computer" }),
    row(info.git, "git", "Install git first (macOS: run xcode-select --install)."),
    row(info.uv, info.uv ? "uv (Python package manager)" : "uv is not installed", "Run ./setup.sh from the project folder; it installs uv."),
    row(info.freeGb >= 6, `Free disk space: ${info.freeGb} GB`, "About 6 GB is needed for the full install."),
    row(true, `Python used by the dashboard: ${info.python}`),
    row(info.ollama, info.ollama ? "Ollama is installed (optional, chapter 7 scoring)" : "Ollama not found (optional, chapter 7 scoring)", "Optional: install from ollama.com, then run: ollama pull llama3"),
  );
  $("#book-path").value = info.bookPath || "";
  $("#book-state").textContent = info.bookPath ? "Remembered: " + info.bookPath + ". Change it above, or leave it as it is." : "No book added yet.";
  $("#code-source").value = (info.code || info.codeDefault).replace(/\.git$/, "");
  codeChanged();
  checkClaude();
  $("#verified-sha").textContent = info.verified ? `(${info.verified})` : "";
  if (!info.verified) { const r = document.querySelector('input[name=upstream][value=verified]'); r.disabled = true; }
  const c = info.config;
  if (!document.querySelector(`input[name=upstream][value=${c.upstream}]`).disabled) document.querySelector(`input[name=upstream][value=${c.upstream}]`).checked = true;
  document.querySelector("input[name=extras]").checked = c.extras;
  document.querySelector("input[name=ask]").checked = c.ask;
  if (info.ready) { $("#skip-link").hidden = false; $("#dash-link").hidden = false; $("#start-btn").textContent = "Apply changes"; }
  if (info.running) showProgress();
  return info;
}

$("#setup-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const f = new FormData(e.target);
  const body = { upstream: f.get("upstream"), extras: f.has("extras"), ask: f.has("ask"), book: (f.get("book") || "").trim(), code: (f.get("code") || "").trim() };
  $("#form-error").hidden = true;
  try {
    await api("/api/setup/run", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    showProgress();
  } catch (err) { const el = $("#form-error"); el.textContent = err.message; el.hidden = false; }
});

async function checkClaude() {
  const box = $("#claude-box");
  try { renderClaude(box, await api("/api/claude/status"), checkClaude); }
  catch (e) { box.textContent = e.message; }
}
$("input[name=ask]").addEventListener("change", (e) => { $("#claude-box").hidden = !e.target.checked; });
addEventListener("focus", () => { if (!$("#claude-box").hidden && !$("#form-view").hidden) checkClaude(); });  // back from installing in a terminal

// A GitHub address can follow "latest" or "verified"; a folder is used as it is, so the choice does not apply.
function codeChanged() {
  const v = $("#code-source").value.trim();
  const isUrl = v === "" || /^(https?:\/\/|git@)/i.test(v);
  $("#version-opts").hidden = !isUrl;
  $("#code-state").textContent = isUrl ? "Will be cloned from this address." : "Will use this folder where it is (not copied).";
}
$("#code-source").addEventListener("input", codeChanged);

let timer = null;
function showProgress() {
  $("#form-view").hidden = true; $("#progress-view").hidden = false;
  $("#done-link").hidden = true; $("#retry-btn").hidden = true; $("#progress-msg").hidden = true;
  clearInterval(timer);
  timer = setInterval(pollStatus, 1500); pollStatus();
}
const ICON = { waiting: "○", running: "◐", done: "✓", failed: "✗" };
async function pollStatus() {
  const s = await api("/api/setup/status");
  $("#steps").replaceChildren(...s.steps.map((st) => {
    const li = document.createElement("li"); li.className = "step " + st.status;
    li.textContent = `${ICON[st.status] || ""} ${st.name}`; return li;
  }));
  const log = $("#setup-log"); log.textContent = s.log; log.scrollTop = log.scrollHeight;
  if (s.state === "done") {
    clearInterval(timer); $("#progress-title").textContent = "All set";
    const m = $("#progress-msg"); m.hidden = false; m.className = "result passed"; m.textContent = "Setup finished and the self-check passed.";
    $("#done-link").hidden = false;
  } else if (s.state === "failed") {
    clearInterval(timer); $("#progress-title").textContent = "Setup did not finish";
    const m = $("#progress-msg"); m.hidden = false; m.className = "result failed"; m.textContent = s.error;
    $("#retry-btn").hidden = false;
  }
}
$("#retry-btn").onclick = () => { $("#progress-view").hidden = true; $("#form-view").hidden = false; };

loadInfo().then(() => { $("#claude-box").hidden = !$("input[name=ask]").checked; });
