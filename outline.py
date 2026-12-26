"""Code outline of the author's checkout, and the book-to-code map.

Everything here is deterministic and offline. The notebooks in the author's repo use the book's own section
numbers in their headings (for example "3.5.3 Implementing a compact causal attention class"), so a section of the
book's contents list can be matched to the notebook cell and the classes and functions defined under it.
"""
import ast
import json
import re
from pathlib import Path

HEADING_RE = re.compile(r"^(#{1,6})\s+(\d+(?:\.\d+)*)\s+(.*)$")
PDF_LINE_RE = re.compile(r"^(\s*)(\d+(?:\.\d+)*)\s+(.*?)\s+\(page (\d+)\)\s*$")
SKIP_SCRIPTS = {"tests.py", "previous_chapters.py"}


def _defs(source):
    lines = [ln for ln in source.splitlines() if not ln.lstrip().startswith(("!", "%"))]
    try:
        tree = ast.parse("\n".join(lines))
    except SyntaxError:
        return []
    return [f"class {n.name}" for n in tree.body if isinstance(n, ast.ClassDef)] + \
           [f"def {n.name}" for n in tree.body if isinstance(n, ast.FunctionDef)]


def notebook_sections(path):
    """Numbered sections of a notebook: [{num, title, cell, defs}] (cell numbers start at 1)."""
    nb = json.loads(Path(path).read_text())
    sections, cur = [], None
    for i, cell in enumerate(nb.get("cells", []), 1):
        src = "".join(cell.get("source", []))
        if cell.get("cell_type") == "markdown":
            for line in src.splitlines():
                m = HEADING_RE.match(line)
                if m:
                    cur = {"num": m.group(2), "title": m.group(3).strip(), "cell": i, "defs": []}
                    sections.append(cur)
        elif cell.get("cell_type") == "code" and cur is not None:
            for d in _defs(src):
                if d not in cur["defs"]:
                    cur["defs"].append(d)
    return sections


def py_outline(path):
    try:
        tree = ast.parse(Path(path).read_text())
    except (OSError, SyntaxError):
        return []
    items = [f"class {n.name} (line {n.lineno})" for n in tree.body if isinstance(n, ast.ClassDef)]
    items += [f"def {n.name} (line {n.lineno})" for n in tree.body if isinstance(n, ast.FunctionDef)]
    return items[:30]


def code_sections(code_dir, chapters):
    """{section number: {nb, cell, title, defs}} from each chapter's main notebook."""
    out = {}
    for c in chapters:
        nb_rel = c["notebooks"][0]["path"]
        nb = Path(code_dir) / nb_rel
        if not nb.is_file():
            continue
        for s in notebook_sections(nb):
            out.setdefault(s["num"], {"nb": nb_rel, "cell": s["cell"], "title": s["title"], "defs": s["defs"]})
    return out


def generate_code_outline(code_dir, chapters, commit):
    code_dir = Path(code_dir)
    lines = [
        "# Code outline of the author's repository",
        f"<!-- generated from rasbt/LLMs-from-scratch commit {commit}. Refresh: python server.py --refresh-outline -->",
        f"Author's code version: {commit}",
        "",
        "Cell numbers count every notebook cell from 1. Section numbers are the book's own.",
    ]
    for c in chapters:
        folder = Path(c["notebooks"][0]["path"]).parent
        lines += ["", f"## Chapter {c['number']}: {c['title']}  ({folder}/)",
                  "Notebooks: " + ", ".join(Path(n["path"]).name for n in c["notebooks"])]
        main = code_dir / folder
        for py in sorted(main.glob("*.py")) if main.is_dir() else []:
            if py.name in SKIP_SCRIPTS:
                continue
            items = py_outline(py)
            lines.append(f"- {py.name}: " + ("; ".join(items) if items else "(script)"))
        root = main.parent
        bonus = sorted(d.name for d in root.iterdir() if d.is_dir() and d.name != main.name and not d.name.startswith(".")) \
            if root.is_dir() else []
        if bonus:
            lines.append("Bonus folders (beyond the book): " + ", ".join(bonus))
        nb = code_dir / c["notebooks"][0]["path"]
        if nb.is_file():
            lines.append(f"Sections of {nb.name}:")
            for s in notebook_sections(nb):
                lines.append(f"  - {s['num']} {s['title']} (cell {s['cell']})" + (": " + ", ".join(s["defs"][:8]) if s["defs"] else ""))
    pkg = code_dir / "pkg" / "llms_from_scratch"
    if pkg.is_dir():
        lines += ["", "## Library: pkg/llms_from_scratch/"]
        for py in sorted(pkg.glob("*.py")):
            if py.stem == "__init__":
                continue
            classes = [i for i in py_outline(py) if i.startswith("class")]
            lines.append(f"- {py.name}: " + ("; ".join(classes) if classes else "(functions)"))
    return "\n".join(lines) + "\n"


def outline_commit(text):
    m = re.search(r"generated from rasbt/LLMs-from-scratch commit ([0-9a-f]+)", text or "")
    return m.group(1) if m else None


def book_code_map(pdf_outline_text, sections, chapters):
    """Match the PDF's contents list to notebook sections. Returns Markdown."""
    by_number = {c["number"]: c for c in chapters}
    rows, matched = [], 0
    for line in pdf_outline_text.splitlines():
        m = PDF_LINE_RE.match(line)
        if not m:
            continue
        _, num, title, page = m.groups()
        if "." not in num:
            c = by_number.get(int(num))
            if c:
                rows.append(f"- Chapter {num} {title} (book p. {page}) -> {Path(c['notebooks'][0]['path']).parent}/")
            continue
        s = sections.get(num)
        if s:
            matched += 1
            rows.append(f"- {num} {title} (book p. {page}) -> {s['nb']}, cell {s['cell']}"
                        + (": defines " + ", ".join(s["defs"][:8]) if s["defs"] else ""))
    header = ("# Book to code map\n"
              "Each line links a section of the book's contents (viewer page numbers) to the notebook cell where the "
              "author's code for that section starts, and the classes and functions defined there.\n"
              f"{matched} sections matched.\n\n")
    return header + "\n".join(rows) + "\n"
