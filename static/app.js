import * as pdfjs from "/static/vendor/pdfjs/pdf.min.mjs";
pdfjs.GlobalWorkerOptions.workerSrc = "/static/vendor/pdfjs/pdf.worker.min.mjs";
import { marked } from "/static/vendor/marked/marked.esm.js";
import DOMPurify from "/static/vendor/dompurify/purify.es.mjs";

import { renderClaude } from "/static/claude.js";
const $ = (s) => document.querySelector(s);
const el = (tag, attrs = {}, ...kids) => {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") e.className = v;
    else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else e.setAttribute(k, v);
  }
  for (const kid of kids.flat()) e.append(kid instanceof Node ? kid : document.createTextNode(kid ?? ""));
  return e;
};
const OFFLINE = "Cannot reach the dashboard. It may have been stopped or restarted. Reload this page, or run ./start.sh again.";
const api = async (path, opts) => {
  let r;
  try { r = await fetch(path, opts); } catch { throw new Error(OFFLINE); }
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || r.statusText);
  return r.json();
};

/* ------------------------------------------------------------ tabs */
const savedLayout = JSON.parse(localStorage.getItem("layout") || "{}");
const layout = { page: savedLayout.page === "code" || savedLayout.page === "learn" ? "code" : "read", collapseLeft: !!savedLayout.collapseLeft, collapseAsk: !!savedLayout.collapseAsk, split: Math.min(0.8, Math.max(0.2, Number(savedLayout.split) || 0.5)) };
function applyLayout() {
  if (layout.collapseLeft && layout.collapseAsk) layout.collapseAsk = false;  // one panel always stays open
  if (document.body.classList.contains("no-ask")) layout.collapseLeft = layout.collapseAsk = false;  // Ask switched off in Setup
  const b = document.body;
  b.classList.toggle("page-code", layout.page === "code");
  b.classList.toggle("page-read", layout.page === "read");
  b.classList.toggle("collapse-left", layout.collapseLeft);
  b.classList.toggle("collapse-ask", layout.collapseAsk);
  document.querySelector("main").style.setProperty("--split", layout.split);
  document.querySelectorAll("[data-page]").forEach((m) => m.setAttribute("aria-selected", m.dataset.page === layout.page));
  // « and » are both always there: they move the divider one step. View: left only, both, right only.
  const view = layout.collapseAsk ? "left" : layout.collapseLeft ? "right" : "both";
  const L = $("#pane-left"), R = $("#pane-right");
  L.disabled = view === "right"; R.disabled = view === "left";
  L.title = view === "left" ? "Show both sides" : view === "both" ? "Hide the left side (Ask only)" : "";
  R.title = view === "right" ? "Show both sides" : view === "both" ? "Hide Ask (left side only)" : "";
  L.setAttribute("aria-label", L.title || "Left side hidden"); R.setAttribute("aria-label", R.title || "Ask hidden");
  localStorage.setItem("layout", JSON.stringify(layout));
  if (layout.page === "read" && !layout.collapseLeft && typeof renderPage === "function") renderPage();  // page width follows the panel width
  if (layout.page === "read" && !layout.collapseLeft && b.classList.contains("no-book") && !$("#no-book").hidden) setTimeout(() => $("#pdf-path").focus(), 0);
}
// Two pages, Read (the book) and Code (the author's code). The Ask panel sits beside both. Either side can be
// hidden with « and », and the other then takes the whole window.
const goPage = (p) => { layout.page = p; applyLayout(); };
const showBook = () => { layout.page = "read"; layout.collapseLeft = false; applyLayout(); };
document.querySelectorAll("[data-page]").forEach((m) => m.addEventListener("click", () => goPage(m.dataset.page)));
const collapseLeft = () => { layout.collapseLeft = true; layout.collapseAsk = false; applyLayout(); };
$("#pane-left").onclick = () => {   // « : left only -> both -> right only
  if (layout.collapseAsk) { layout.collapseAsk = false; applyLayout(); } else if (!layout.collapseLeft) collapseLeft();
};
$("#pane-right").onclick = () => {  // » : right only -> both -> left only
  if (layout.collapseLeft) { layout.collapseLeft = false; applyLayout(); } else if (!layout.collapseAsk) { layout.collapseAsk = true; layout.collapseLeft = false; applyLayout(); }
};
// Divider between the left page (Read or Code) and Ask: drag, arrow keys, double-click to reset.
const splitter = $("#splitter"), mainEl = document.querySelector("main");
const setSplit = (r, save = true) => {
  layout.split = Math.min(0.8, Math.max(0.2, r));
  mainEl.style.setProperty("--split", layout.split);
  splitter.setAttribute("aria-valuenow", Math.round(layout.split * 100));
  if (save) localStorage.setItem("layout", JSON.stringify(layout));
};
splitter.addEventListener("pointerdown", (e) => {
  splitter.setPointerCapture(e.pointerId); document.body.classList.add("resizing"); e.preventDefault();
});
splitter.addEventListener("pointermove", (e) => {
  if (!splitter.hasPointerCapture(e.pointerId)) return;
  const box = mainEl.getBoundingClientRect(); dragRatio = (e.clientX - box.left) / box.width; setSplit(dragRatio, false);
});
let dragRatio = 0.5;
const endDrag = (e) => {
  if (splitter.hasPointerCapture(e.pointerId)) splitter.releasePointerCapture(e.pointerId);
  document.body.classList.remove("resizing");
  if (dragRatio > 0.93) { setSplit(layout.split); layout.collapseAsk = true; layout.collapseLeft = false; applyLayout(); }       // dragged to the right edge: Ask collapses
  else if (dragRatio < 0.07) { setSplit(layout.split); layout.collapseLeft = true; layout.collapseAsk = false; applyLayout(); }   // dragged to the left edge
  else setSplit(layout.split);
  dragRatio = 0.5;
};
splitter.addEventListener("pointerup", endDrag); splitter.addEventListener("pointercancel", endDrag);
splitter.addEventListener("dblclick", () => setSplit(0.5));
splitter.addEventListener("keydown", (e) => {
  if (e.key === "ArrowLeft") { setSplit(layout.split - 0.03); e.preventDefault(); }
  else if (e.key === "ArrowRight") { setSplit(layout.split + 0.03); e.preventDefault(); }
  else if (e.key === "Home" || e.key === "Enter") { setSplit(0.5); e.preventDefault(); }
});

/* ------------------------------------------------------------ PDF reader */
const DB = "book-store";
const idb = () => new Promise((res, rej) => {
  const r = indexedDB.open(DB, 1);
  r.onupgradeneeded = () => r.result.createObjectStore("files");
  r.onsuccess = () => res(r.result);
  r.onerror = () => rej(r.error);
});
const idbGet = async () => { const db = await idb(); return new Promise((res) => { const q = db.transaction("files").objectStore("files").get("book"); q.onsuccess = () => res(q.result); q.onerror = () => res(null); }); };
const idbPut = async (buf) => { const db = await idb(); return new Promise((res) => { const t = db.transaction("files", "readwrite"); t.objectStore("files").put(buf, "book"); t.oncomplete = res; }); };

let lastWidth = 0;
let doc = null, pageNum = Number(localStorage.getItem("page") || 1), zoom = Number(localStorage.getItem("zoom") || 1), outline = [];

async function openDoc(data) {
  // decoders, fonts and colour profiles pdf.js needs for some images and fonts (bundled, so nothing is fetched from the web)
  const V = "/static/vendor/pdfjs/";
  doc = await pdfjs.getDocument({ data, wasmUrl: V + "wasm/", iccUrl: V + "iccs/", standardFontDataUrl: V + "standard_fonts/", cMapUrl: V + "cmaps/", cMapPacked: true }).promise;
  $("#no-book").hidden = true;
  $("#pages").hidden = false;
  $("#page-count").textContent = doc.numPages;
  $("#page-input").max = doc.numPages;
  pageNum = Math.min(Math.max(1, pageNum), doc.numPages);
  await loadOutline();
  pageEls = [];  // force a fresh column for the new book
  renderPage(true);
}

function setNoBook(none) {
  document.body.classList.toggle("no-book", none);
  // first visit and no PDF yet: open on Code (Read would only show the add-your-book card)
  if (none && !savedLayout.page && layout.page === "read") { layout.page = "code"; applyLayout(); }
}

function showBookLocation(status) {
  const box = $("#book-loc");
  box.hidden = !status || !status.found;
  if (box.hidden) return;
  const name = status.path.split(/[\\/]/).pop();
  box.textContent = name;
  box.title = status.path + "\nClick to use a different book";
  box.onclick = () => { showBook(); showBookCard(status.path); };
}

function showBookCard(prefill = "", problem = "") {
  $("#no-book").hidden = false;
  $("#pages").hidden = true;
  $("#pdf-path").value = prefill;
  setTimeout(() => $("#pdf-path").focus(), 0);
  $("#pdf-path-msg").textContent = problem;
  $("#no-book-cancel").hidden = !doc;
  if (doc) $("#no-book-cancel").onclick = () => { $("#no-book").hidden = true; $("#pages").hidden = false; };
}

async function loadBook() {
  let status = null;
  try {
    status = await api("/api/book/status");
    if (status.found) {
      const buf = await (await fetch("/api/book")).arrayBuffer();
      if (status.position) { pageNum = status.position.page; zoom = status.position.zoom || 1; }  // resume where you stopped
      setNoBook(false);
      showBookLocation(status);
      return openDoc(buf);
    }
  } catch { /* fall through to the stored copy */ }
  if (!status || !status.missing) {
    const stored = await idbGet();
    if (stored) { setNoBook(false); return openDoc(stored.slice(0)); }
  }
  setNoBook(true);
  showBookCard(status && status.missing ? status.missing : "",
    status && status.missing ? "The PDF is no longer at the location you gave. Give its new location." : "");
}

$("#pdf-file").addEventListener("change", async (e) => {
  const f = e.target.files[0];
  if (!f) return;
  const buf = await f.arrayBuffer();
  await idbPut(buf.slice(0));
  try { await fetch("/api/book/upload", { method: "POST", headers: { "Content-Type": "application/pdf" }, body: buf }); pollIndex(); } catch { /* the viewer still works without the index */ }
  pageNum = 1;
  $("#no-book").hidden = true; $("#pages").hidden = false;
  setNoBook(false); showBook();
  openDoc(buf);
  api("/api/book/status").then(showBookLocation).catch(() => {});
});

$("#pdf-path").addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); $("#pdf-path-btn").click(); } });
$("#pdf-path-btn").addEventListener("click", async () => {
  const msg = $("#pdf-path-msg");
  msg.textContent = "Checking...";
  try {
    await api("/api/book/path", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ path: $("#pdf-path").value }) });
    msg.textContent = "";
    $("#no-book").hidden = true; $("#pages").hidden = false;
    setNoBook(false); showBook();
    pageNum = 1;
    const status = await api("/api/book/status");
    const buf = await (await fetch("/api/book")).arrayBuffer();
    showBookLocation(status);
    openDoc(buf);
    pollIndex();
  } catch (e) { msg.textContent = e.message; }
});

// Continuous scroll: every page is a box of the right size in one long column. Only pages near the viewport are
// drawn (and far ones are released), so a 500-page book stays light.
let pageEls = [], fitScale = 1, buildGen = 0, building = false, rebuildAgain = false, scrollTick = 0;
const wrapEl = $("#canvas-wrap");

async function drawPage(n, gen) {
  const box = pageEls[n - 1];
  if (!box || box.dataset.drawn || gen !== buildGen) return;
  box.dataset.drawn = "1";
  try {
    const page = await doc.getPage(n);
    if (gen !== buildGen || !box.isConnected) return;
    const dpr = window.devicePixelRatio || 1;
    const vp = page.getViewport({ scale: fitScale * dpr });
    const c = document.createElement("canvas");
    c.width = vp.width; c.height = vp.height;
    c.style.width = vp.width / dpr + "px"; c.style.height = vp.height / dpr + "px";
    await page.render({ canvasContext: c.getContext("2d"), viewport: vp }).promise;
    if (gen !== buildGen || !box.isConnected || !box.dataset.drawn) { c.width = 0; return; }
    box.replaceChildren(c);
  } catch (e) {
    if (gen === buildGen) delete box.dataset.drawn;  // let the next scroll try this page again instead of leaving it blank
  }
}
function releasePage(box) { if (box.dataset.drawn) { delete box.dataset.drawn; box.replaceChildren(); } }

// Which pages to keep drawn is decided from the scroll position itself (not from IntersectionObserver, which Safari
// reports late while scrolling): everything within about a screen and a half of the viewport.
function firstAtOrAfter(y) {
  let lo = 0, hi = pageEls.length - 1;
  while (lo < hi) { const mid = (lo + hi) >> 1; if (pageEls[mid].offsetTop + pageEls[mid].offsetHeight >= y) hi = mid; else lo = mid + 1; }
  return lo;
}
function drawVisible() {
  if (!pageEls.length) return;
  const h = wrapEl.clientHeight, top = wrapEl.scrollTop;
  const from = firstAtOrAfter(top - h * 1.5), to = Math.min(pageEls.length - 1, firstAtOrAfter(top + h * 2.5));
  const near = firstAtOrAfter(top), nearEnd = firstAtOrAfter(top + h);
  for (let i = near; i <= nearEnd; i++) drawPage(i + 1, buildGen);      // what you can see first
  for (let i = from; i <= to; i++) drawPage(i + 1, buildGen);           // then the pages around it
  const keepFrom = firstAtOrAfter(top - h * 3), keepTo = Math.min(pageEls.length - 1, firstAtOrAfter(top + h * 4));
  for (let i = 0; i < pageEls.length; i++) if ((i < keepFrom || i > keepTo) && pageEls[i].dataset.drawn) releasePage(pageEls[i]);
}

function showCurrent() {
  $("#page-input").value = pageNum;
  if (!askRangeManual) { $("#ask-from").value = pageNum; $("#ask-to").value = pageNum; }
  $("#zoom-label").textContent = zoom === 1 ? "Fit" : Math.round(zoom * 100) + "%";
  localStorage.setItem("page", pageNum); localStorage.setItem("zoom", zoom);
  clearTimeout(saveTimer); saveTimer = setTimeout(savePosition, 600);
}
// Also kept by the dashboard itself, so it survives a different browser or cleared browser data.
let saveTimer = 0;
const savePosition = () => { if (doc) fetch("/api/book/position", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ page: pageNum, zoom }) }).catch(() => {}); };
addEventListener("pagehide", () => { if (doc) navigator.sendBeacon("/api/book/position", new Blob([JSON.stringify({ page: pageNum, zoom })], { type: "application/json" })); });
const scrollToPage = (n) => { const box = pageEls[n - 1]; if (box) wrapEl.scrollTop = box.offsetTop; };

// Build (or rebuild) the column. Called on open, zoom, and when the pane width changes.
async function renderPage(force = false) {
  if (!doc || !wrapEl.clientWidth) return;
  if (!force && pageEls.length === doc.numPages && Math.abs(wrapEl.clientWidth - lastWidth) <= 2) return;
  if (building) { rebuildAgain = true; return; }
  building = true;
  try {
    const keep = pageNum;
    const first = await doc.getPage(1);
    const v1 = first.getViewport({ scale: 1 });
    lastWidth = wrapEl.clientWidth;
    fitScale = (Math.max(200, lastWidth) / v1.width) * zoom;
    buildGen++;
    const host = $("#pages"), frag = document.createDocumentFragment();
    pageEls = [];
    for (let n = 1; n <= doc.numPages; n++) {
      const box = el("div", { class: "pg", "data-n": n });
      box.style.width = v1.width * fitScale + "px"; box.style.height = v1.height * fitScale + "px";
      pageEls.push(box); frag.append(box);
    }
    host.replaceChildren(frag);
    pageNum = keep; showCurrent(); scrollToPage(keep);
    drawVisible();
  } finally {
    building = false;
    if (rebuildAgain) { rebuildAgain = false; renderPage(true); }
  }
}

// The page number follows the scroll position: the page under the top quarter of the pane.
wrapEl.addEventListener("scroll", () => {
  if (scrollTick || !pageEls.length) return;
  scrollTick = requestAnimationFrame(() => {
    scrollTick = 0;
    const line = wrapEl.scrollTop + wrapEl.clientHeight * 0.25;
    let lo = 0, hi = pageEls.length - 1;
    while (lo < hi) { const mid = (lo + hi + 1) >> 1; if (pageEls[mid].offsetTop <= line) lo = mid; else hi = mid - 1; }
    if (lo + 1 !== pageNum) { pageNum = lo + 1; showCurrent(); }
    drawVisible();
  });
}, { passive: true });

const goto = (n) => { if (!doc) return; pageNum = Math.min(Math.max(1, n), doc.numPages); showCurrent(); scrollToPage(pageNum); drawVisible(); };

$("#prev").onclick = () => goto(pageNum - 1);
$("#next").onclick = () => goto(pageNum + 1);
$("#page-input").onchange = (e) => goto(Number(e.target.value));
$("#zoom-in").onclick = () => { zoom = Math.min(3, Math.round((zoom + 0.15) * 100) / 100); renderPage(true); };
$("#zoom-out").onclick = () => { zoom = Math.max(0.5, Math.round((zoom - 0.15) * 100) / 100); renderPage(true); };
$("#zoom-label").onclick = () => { zoom = 1; renderPage(true); };  // back to full width
new ResizeObserver(() => renderPage()).observe(wrapEl);
$("#toc-btn").onclick = () => { $("#toc").hidden = !$("#toc").hidden; };
document.addEventListener("keydown", (e) => {
  if (["INPUT", "TEXTAREA", "SELECT"].includes(e.target.tagName) || layout.page !== "read" || layout.collapseLeft || e.target.closest("#ask-panel")) return;
  if (e.key === "ArrowRight" || e.key === "PageDown") goto(pageNum + 1);
  if (e.key === "ArrowLeft" || e.key === "PageUp") goto(pageNum - 1);
});

async function loadOutline() {
  outline = [];
  const toc = $("#toc"); toc.replaceChildren();
  const items = await doc.getOutline();
  if (!items) { toc.append(el("p", { class: "muted" }, "This PDF has no contents list.")); return; }
  const walk = async (list, depth) => {
    for (const it of list) {
      let page = null;
      try {
        const dest = typeof it.dest === "string" ? await doc.getDestination(it.dest) : it.dest;
        page = dest ? (await doc.getPageIndex(dest[0])) + 1 : null;
      } catch { /* entry without a usable target */ }
      outline.push({ title: it.title, page, depth });
      if (page) toc.append(el("button", { class: "l" + Math.min(depth, 2) + (depth === 0 ? " l0" : ""), onclick: () => goto(page) }, it.title));
      if (it.items?.length) await walk(it.items, depth + 1);
    }
  };
  await walk(items, 0);
}

// Jump to a chapter using the PDF's own contents list (so it works for any edition).
export function readChapter(number, title) {
  showBook();
  const sel = $("#ask-chapter"); if (sel) sel.value = "ch0" + number;
  const hit = outline.find((o) => o.page && o.depth <= 1 && new RegExp("^" + number + "\\s").test(o.title.trim()))
    || outline.find((o) => o.page && o.title.toLowerCase().includes(title.toLowerCase()));
  if (hit) goto(hit.page);
}

// Text search over the book, page by page from the current page.
let lastTerm = "";
async function searchNext() {
  const term = $("#search").value.trim().toLowerCase();
  if (!doc || !term) return;
  const start = term === lastTerm ? pageNum + 1 : pageNum;
  lastTerm = term;
  const status = $("#search-status");
  for (let i = 0; i < doc.numPages; i++) {
    const n = ((start - 1 + i) % doc.numPages) + 1;
    status.textContent = "Searching page " + n + "...";
    const text = (await (await doc.getPage(n)).getTextContent()).items.map((t) => t.str).join(" ").toLowerCase();
    if (text.includes(term)) { status.textContent = "Found on page " + n; goto(n); return; }
  }
  status.textContent = "Not found";
}
$("#search-next").onclick = searchNext;
$("#search").addEventListener("keydown", (e) => { if (e.key === "Enter") searchNext(); });

/* ------------------------------------------------------------ learn */
async function loadHealth(refresh = false) {
  const box = $("#health");
  box.textContent = "Checking...";
  const items = await api("/api/health" + (refresh ? "?refresh=true" : ""));
  box.replaceChildren(...items.map((i) => el("div", { class: "h-item " + (i.ok ? "ok" : "bad") },
    i.name + ": " + i.detail, !i.ok && i.fix ? el("span", { class: "fix" }, i.fix) : "")));
}
$("#health-refresh").onclick = () => loadHealth(true);

async function poll(id, resultEl, logEl, done, misses = 0) {
  let j;
  try { j = await api("/api/jobs/" + id); }
  catch (e) {
    if (misses < 5 && e.message === OFFLINE) return setTimeout(() => poll(id, resultEl, logEl, done, misses + 1), 1500);  // brief restart
    resultEl.className = "result failed";
    resultEl.textContent = e.message === OFFLINE ? OFFLINE
      : "The dashboard was restarted while this was running, so its result was lost. Run it again.";
    return done();
  }
  resultEl.className = "result " + j.status;
  resultEl.textContent = j.status === "running" ? "Running" + (j.current ? ": " + j.current : "") + "..." : j.summary;
  logEl.textContent = j.log;
  logEl.scrollTop = logEl.scrollHeight;
  if (j.status === "running") setTimeout(() => poll(id, resultEl, logEl, done), 1000);
  else done();
}

function chapterCard(c) {
  const result = el("div", { class: "result", hidden: "" });
  const log = el("pre", { class: "log" });
  const logBox = el("details", { hidden: "" }, el("summary", {}, "Technical details"), log);
  const hist = el("div");
  const btns = [];

  const start = async (action, btn) => {
    btns.forEach((b) => (b.disabled = true));
    result.hidden = false; logBox.hidden = false; result.className = "result running"; result.textContent = "Starting...";
    try {
      const { id } = await api(`/api/run/${c.id}/${action}`, { method: "POST" });
      poll(id, result, log, () => { btns.forEach((b) => (b.disabled = false)); loadHistory(); });
    } catch (e) { result.className = "result failed"; result.textContent = e.message; btns.forEach((b) => (b.disabled = false)); }
  };

  const mkBtn = (label, fn, cls = "") => { const b = el("button", { class: cls, onclick: () => fn(b) }, label); btns.push(b); return b; };
  const note = el("p", { class: "muted" });
  const openNb = async (i) => {
    try { const { url } = await api(`/api/notebook/${c.id}/${i}`, { method: "POST" }); window.open(url, "_blank", "noopener"); note.textContent = ""; }
    catch (e) { note.textContent = e.message; }
  };

  const nbRow = el("div", { class: "nbs" }, el("strong", {}, "Notebooks (your own copy, safe to edit):"));
  c.notebooks.forEach((n) => nbRow.append(el("button", { onclick: () => openNb(n.index) }, n.label)));
  if (c.github) nbRow.append(el("a", { class: "btnlink gh", href: c.github, target: "_blank", rel: "noopener noreferrer", title: "This chapter's folder on the author's GitHub" }, "View on GitHub"));

  const srcRow = el("div", { class: "nbs" }, el("strong", {}, "Source code (read-only):"));
  (c.sources || []).forEach((f) => srcRow.append(el("button", { title: f.path, onclick: () => openSource(c, f) }, f.label)));

  const loadHistory = async () => {
    const rows = await api("/api/history?chapter=" + c.id);
    hist.replaceChildren(rows.length ? el("table", { class: "hist" }, rows.slice(0, 8).map((r) => el("tr", {},
      el("td", {}, r.at.replace("T", " ").replace("+00:00", " UTC")), el("td", {}, r.action === "quick" ? "quick run" : "checks"),
      el("td", {}, r.ok ? "passed" : "failed"), el("td", {}, r.seconds + "s")))) : el("p", { class: "muted" }, "No runs yet."));
  };
  loadHistory();

  return el("div", { class: "card s" + c.stage, id: c.id },
    el("div", { class: "row" },
      el("h2", {}, el("span", { class: "num" }, "Chapter " + c.number), c.title),
      el("button", { onclick: () => readChapter(c.number, c.title) }, "Read this chapter")),
    el("p", {}, c.learn),
    c.notes ? el("p", { class: "muted" }, c.notes) : "",
    nbRow, (c.sources || []).length ? srcRow : "", note,
    el("div", { class: "actions" },
      mkBtn("Run checks", (b) => start("tests", b), "primary"),
      c.quick ? mkBtn("Quick run: " + c.quick.est, (b) => start("quick", b)) : ""),
    result, logBox,
    el("details", {}, el("summary", {}, "Try changing this"), el("ul", { class: "tries" }, c.tries.map((t) => el("li", {}, t)))),
    el("details", {}, el("summary", {}, "Run history"), hist));
}

async function loadChapters() {
  const chapters = await api("/api/chapters");
  const sel = $("#ask-chapter");
  chapters.forEach((c) => sel.append(el("option", { value: c.id }, `Chapter ${c.number}: ${c.title}`)));
  const box = $("#chapters"); box.replaceChildren();
  let stage = null;
  for (const c of chapters) {
    if (c.stage !== stage) { stage = c.stage; box.append(el("div", { class: "stage s" + c.stage }, c.stageTitle)); }
    box.append(chapterCard(c));
  }
}

async function loadCodeOutline() {
  try {
    const o = await api("/api/outline");
    const box = $("#outline-msg"), btn = $("#outline-btn");
    box.textContent = !o.stored ? "Code outline: not generated yet."
      : o.stale ? `Code outline is from author's commit ${o.stored}; your code is at ${o.head}.`
      : `Code outline is current (${o.stored}).`;
    btn.hidden = !(o.stale || !o.stored);
    btn.onclick = async () => { btn.disabled = true; await api("/api/outline/refresh", { method: "POST" }); await loadCodeOutline(); btn.disabled = false; };
  } catch { /* ignore */ }
}

async function loadSync() {
  const msg = $("#sync-msg"), btn = $("#sync-btn");
  try {
    const st = await api("/api/upstream");
    msg.textContent = "Author's code: " + st.message;
    btn.hidden = st.state !== "behind";
    btn.onclick = async () => {
      btn.disabled = true;
      try { const r = await api("/api/upstream/update", { method: "POST" }); msg.textContent = "Author's code: " + r.message + " Re-run the checks to confirm."; btn.hidden = true; }
      catch (e) { msg.textContent = e.message; }
      btn.disabled = false;
    };
  } catch (e) { msg.textContent = "Author's code: " + e.message; }
}


/* ------------------------------------------------------------ ask */
DOMPurify.addHook("afterSanitizeAttributes", (n) => {
  if (n.tagName === "A") { n.setAttribute("target", "_blank"); n.setAttribute("rel", "noopener noreferrer"); }
});
const renderMd = (t) => DOMPurify.sanitize(marked.parse(t, { gfm: true }));
let askSession = null, askBusy = false, askRangeManual = false;
$("#ask-from").addEventListener("input", () => (askRangeManual = true));
$("#ask-to").addEventListener("input", () => (askRangeManual = true));

// Book index: built once on this computer when a PDF is supplied.
async function pollIndex() {
  try {
    const st = await api("/api/book/index");
    const note = $("#ask-ctx-note"), box = $("#ask-book");
    if (st.state === "building") { note.textContent = `Indexing your book... ${st.done}/${st.total || "?"}`; setTimeout(pollIndex, 1500); }
    else if (st.state === "ready") { note.textContent = "Book indexed (one time)."; box.disabled = false; }
    else if (st.hasBook) { note.textContent = "Your book will be indexed once, when you ask your first question."; box.disabled = false; }
    else { box.checked = false; box.disabled = true; note.textContent = "No book added yet (give its location on the Read page)."; }
  } catch { /* server restarting */ }
}
pollIndex();

async function pagesForQuestion() {
  if (!$("#ask-pages").checked || !doc) return [];  // explicit page selection is optional; the book index covers the rest
  let from = Math.max(1, Number($("#ask-from").value) || pageNum);
  let to = Math.min(doc.numPages, Math.max(from, Number($("#ask-to").value) || from));
  to = Math.min(to, from + 11); // at most 12 pages per question
  const out = [];
  for (let n = from; n <= to; n++) {
    const items = (await (await doc.getPage(n)).getTextContent()).items;
    out.push({ page: n, text: items.map((t) => t.str).join(" ").replace(/\s+/g, " ").trim() });
  }
  return out;
}

function addMsg(role, html) {
  $("#ask-empty")?.remove();
  const wrap = el("div", { class: "msg " + role }, el("div", { class: "who" }, role === "user" ? "You" : "Claude"));
  const bubble = el("div", { class: "bubble" + (role === "bot" ? " md" : "") });
  if (html !== undefined) bubble.textContent = html;
  wrap.append(bubble);
  $("#ask-log").append(wrap);
  $("#ask-log").scrollTop = $("#ask-log").scrollHeight;
  return { wrap, bubble };
}

function addCopyButtons(root) {
  root.querySelectorAll("pre").forEach((pre) => {
    if (pre.querySelector(".copy-btn")) return;
    pre.append(el("button", { class: "copy-btn", type: "button", onclick: (e) => { navigator.clipboard.writeText(pre.querySelector("code")?.innerText ?? pre.innerText); e.target.textContent = "Copied"; setTimeout(() => (e.target.textContent = "Copy"), 1200); } }, "Copy"));
  });
}

async function ask(question) {
  if (askBusy || !question.trim()) return;
  askBusy = true; $("#ask-send").disabled = true;
  addMsg("user", question);
  const { bubble } = addMsg("bot");
  bubble.classList.add("typing");
  const tools = el("div", { class: "tools" });
  const statusLine = el("div", { class: "muted" });
  const body = el("div");
  bubble.append(statusLine, tools, body);
  let text = "", scheduled = false;
  const paint = () => { scheduled = false; if (text) statusLine.textContent = ""; body.innerHTML = renderMd(text); $("#ask-log").scrollTop = $("#ask-log").scrollHeight; };
  const schedule = () => { if (!scheduled) { scheduled = true; requestAnimationFrame(paint); } };
  const fail = (msg) => { bubble.classList.remove("typing"); body.append(el("p", { class: "err" }, msg)); };
  try {
    const note = $("#ask-ctx-note");
    note.textContent = "Reading the selected book pages...";
    const pages = await pagesForQuestion();
    note.textContent = "";
    const res = await fetch("/api/ask", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question, session: askSession, chapter: $("#ask-chapter").value || null, pages, book: $("#ask-book").checked }) });
    if (!res.ok) throw new Error((await res.json().catch(() => ({}))).detail || res.statusText);
    const reader = res.body.getReader(), dec = new TextDecoder();
    let buf = "";
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      buf += dec.decode(value, { stream: true });
      let i;
      while ((i = buf.indexOf("\n\n")) >= 0) {
        const line = buf.slice(0, i).replace(/^data: /, ""); buf = buf.slice(i + 2);
        if (!line.trim()) continue;
        const ev = JSON.parse(line);
        if (ev.t === "session") askSession = ev.id;
        else if (ev.t === "block") { if (text) text += "\n\n"; }
        else if (ev.t === "delta") { text += ev.text; schedule(); }
        else if (ev.t === "status") statusLine.textContent = ev.message;
        else if (ev.t === "tool") tools.append(el("span", {}, `${ev.name} ${ev.detail}`));
        else if (ev.t === "error") fail(ev.message);
      }
    }
    paint();
  } catch (e) { paint(); fail(e.message); }
  bubble.classList.remove("typing");
  pollIndex();
  addCopyButtons(bubble);
  askBusy = false; $("#ask-send").disabled = false; $("#ask-input").focus();
}

$("#ask-form").addEventListener("submit", (e) => { e.preventDefault(); const q = $("#ask-input").value; $("#ask-input").value = ""; ask(q); });
$("#ask-input").addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); $("#ask-form").requestSubmit(); } });
document.querySelectorAll(".chip").forEach((c) => c.addEventListener("click", () => ask(c.textContent)));
$("#ask-clear").onclick = () => { askSession = null; $("#ask-log").replaceChildren(); $("#ask-log").append(el("p", { class: "muted ask-empty" }, "New conversation. Ask anything.")); };

/* ------------------------------------------------------------ start */
applyLayout();
loadHealth().catch(() => {});
loadSync();
loadCodeOutline();
loadChapters();
loadBook();


/* ------------------------------------------------------------ source viewer (author's code, read-only) */
const srcDialog = $("#src-dialog");
let srcChapter = null;
async function openSource(chapter, file) {
  srcChapter = chapter;
  $("#src-title").textContent = file.path;
  $("#src-gh").href = file.github || "https://github.com/rasbt/LLMs-from-scratch";
  $("#src-body").textContent = "Loading...";
  srcDialog.showModal();
  try {
    const r = await api("/api/source?path=" + encodeURIComponent(file.path));
    const lines = r.text.split("\n");
    const w = String(lines.length).length;
    $("#src-body").textContent = lines.map((l, i) => String(i + 1).padStart(w, " ") + "  " + l).join("\n");
    $("#src-body").scrollTop = 0;
  } catch (e) { $("#src-body").textContent = e.message; }
}
$("#src-close").onclick = () => srcDialog.close();
srcDialog.addEventListener("click", (e) => { if (e.target === srcDialog) srcDialog.close(); });
$("#src-ask").onclick = () => {
  srcDialog.close();
  layout.collapseAsk = false; applyLayout();
  if (srcChapter) $("#ask-chapter").value = srcChapter.id;
  const q = $("#ask-input"); q.value = "Explain the code in " + $("#src-title").textContent + " in simple terms."; q.focus();
};


/* ------------------------------------------------------------ Ask panel: on only if enabled in Setup, and Claude Code ready */
let askReady = false;
async function loadFeatures() {
  let f;
  try { f = await api("/api/features"); } catch { return; }
  document.body.classList.toggle("no-ask", !f.ask);
  applyLayout();
  if (!f.ask) return;
  const need = $("#ask-need");
  askReady = f.claude.state === "ready";
  need.hidden = askReady;
  $("#ask-log").hidden = !askReady; $("#ask-form").hidden = !askReady;
  if (!askReady) {
    need.replaceChildren();
    const inner = document.createElement("div");
    need.append(inner);
    renderClaude(inner, f.claude, loadFeatures);
    const note = document.createElement("p");
    note.className = "muted small";
    note.append("You can also turn the Ask panel off in ", Object.assign(document.createElement("a"), { href: "/setup", textContent: "Setup" }), ".");
    need.append(note);
  }
}
addEventListener("focus", () => { if (!askReady) loadFeatures(); });  // back from installing or signing in, in a terminal
loadFeatures();
