// Header popups: click the title for what this tool is, click the author's name for the author. Shared by every page.
const LINKS = {
  companion: "https://github.com/RamanaAmbore/llm-from-scratch-companion",
  authorRepo: "https://github.com/rasbt/LLMs-from-scratch",
  book: "https://www.manning.com/books/build-a-large-language-model-from-scratch",
  site: "https://ramanaambore.me",
  profile: "https://github.com/RamanaAmbore",
};

const h = (tag, attrs = {}, ...kids) => {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  e.append(...kids.filter((x) => x !== null && x !== undefined));
  return e;
};
const link = (href, text, cls = "") => h("a", { href, target: "_blank", rel: "noopener noreferrer", class: cls }, text);

function dialog(id, title, ...body) {
  const d = h("dialog", { id, class: "about-dialog", "aria-labelledby": id + "-title" },
    h("div", { class: "about-head" }, h("h2", { id: id + "-title" }, title), h("button", { type: "button", class: "about-close", "aria-label": "Close" }, "×")),
    h("div", { class: "about-body" }, ...body));
  d.querySelector(".about-close").onclick = () => d.close();
  d.addEventListener("click", (e) => { if (e.target === d) d.close(); });   // click outside to close
  document.body.append(d);
  return d;
}

const toolDialog = () => dialog("about-tool", "About this tool",
  h("p", {}, "A ", h("strong", {}, "local learning companion"), " for ", h("em", {}, "Build a Large Language Model (From Scratch)"),
    " by Sebastian Raschka. It brings the book, the author's code and an assistant into one window, and it runs only on your own computer."),
  h("ul", {},
    h("li", {}, h("strong", {}, "Read"), ": your own copy of the book's PDF, with continuous scrolling, contents, search, and it remembers your page."),
    h("li", {}, h("strong", {}, "Code"), ": the author's code chapter by chapter (2 to 7). Open the notebooks in your own editable copy, run checks, and read the source files."),
    h("li", {}, h("strong", {}, "Ask"), ": questions about the code and the book, answered by Claude through your own Claude Code sign-in."),
    h("li", {}, h("strong", {}, "Setup"), ": one page that links your book, clones the code, installs the libraries and checks Claude. Safe to run again.")),
  h("p", { class: "muted" }, "The dashboard listens on 127.0.0.1 only. The book is never copied, uploaded or published, and the author's code is cloned at setup and never edited. This is an unofficial companion, not affiliated with the author or the publisher."),
  h("p", { class: "about-links" }, link(LINKS.companion, "This companion on GitHub"), link(LINKS.authorRepo, "The author's code"), link(LINKS.book, "The book (Manning)")));

const authorDialog = () => dialog("about-author", "Ramana R. Ambore",
  h("p", { class: "about-role" }, "Principal FinTech Engineer & Quant Developer"),
  h("p", {}, "Builds production systems across algorithmic trading, fintech and web platforms, using AI-driven engineering (Claude Code) as a core part of the work. This companion was built while studying the book."),
  h("p", { class: "muted" }, "FRM (GARP), Claude Certified Architect Professional, CFA Level 3 candidate. M.S. in Computer Science."),
  h("p", { class: "about-links" }, link(LINKS.site, "ramanaambore.me", "main-link"), link(LINKS.profile, "GitHub profile")));

const made = {};
function open(kind) {
  made[kind] ||= kind === "tool" ? toolDialog() : authorDialog();
  made[kind].showModal();
}
document.addEventListener("click", (e) => {
  const t = e.target.closest("[data-about]");
  if (t) { e.preventDefault(); open(t.dataset.about); }
});
