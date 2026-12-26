// Shows where the learner stands with Claude Code (the `claude` command-line tool) and the one next step.
// Used by the Setup page and by the Ask panel, so both say the same thing.
const h = (tag, attrs = {}, ...kids) => {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) k.startsWith("on") ? (e[k] = v) : e.setAttribute(k, v);
  e.append(...kids.filter((x) => x !== null && x !== undefined));
  return e;
};

function command(cmd) {
  const copy = h("button", { type: "button", class: "copy" }, "Copy");
  copy.onclick = async () => {
    try { await navigator.clipboard.writeText(cmd); copy.textContent = "Copied"; } catch { copy.textContent = "Select and copy"; }
    setTimeout(() => (copy.textContent = "Copy"), 1500);
  };
  return h("div", { class: "cmd" }, h("code", {}, cmd), copy);
}

export function renderClaude(box, status, onCheck) {
  const check = h("button", { type: "button", onclick: onCheck }, "Check again");
  const parts = [];
  if (status.state === "ready") {
    parts.push(h("p", { class: "ok-line" }, `✓ Claude Code${status.version ? " (" + status.version + ")" : ""} is installed and you are signed in.`));
  } else if (status.state === "signin") {
    parts.push(h("p", {}, h("strong", {}, "Claude Code is installed, but you are not signed in yet.")),
      h("p", { class: "muted" }, "Open a terminal and run this, then sign in with your Claude account in the browser window it opens:"),
      command("claude auth login"),
      h("p", { class: "muted" }, "Then come back here; this checks again by itself, or press the button."), check);
  } else {
    parts.push(h("p", {}, h("strong", {}, "The Ask panel needs Claude Code on this computer.")),
      h("p", { class: "muted" }, "Claude Code is a free command-line tool (you need a Claude account to use it). Install it by running one of these in a terminal:"),
      ...status.install.flatMap((i) => [h("p", { class: "muted small" }, i.label), command(i.cmd)]),
      h("p", { class: "muted" }, "Then sign in with:"), command("claude auth login"),
      h("p", { class: "muted small" }, "The dashboard does not run the installer for you. Details: ",
        h("a", { href: "https://claude.com/claude-code", target: "_blank", rel: "noopener noreferrer" }, "claude.com/claude-code"), "."),
      check);
  }
  box.replaceChildren(...parts);
}
