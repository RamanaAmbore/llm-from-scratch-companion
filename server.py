"""Local dashboard for learning from "Build a Large Language Model (From Scratch)".

Unofficial companion. Book and code by Sebastian Raschka (see NOTICE).
Binds to 127.0.0.1 only. Everything it can run is listed in chapters.json:
requests carry a chapter id and an action name, never a path or a command.
"""
import ast
import atexit
import importlib.metadata as md
import importlib.util
import json
import os
import platform
import re
import secrets
import shutil
import socket
import subprocess
import sys
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

import uvicorn
import outline as outline_lib
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

ROOT = Path(__file__).resolve().parent
CODE = ROOT / "LLMs-from-scratch"
RUNS = ROOT / "runs"
BOOK_DIR = ROOT / "book"
MY_WORK = ROOT / "my-work"
CONFIG = ROOT / "config.json"
OUTLINE_FILE = ROOT / "CODE_OUTLINE.md"
UPSTREAM_URL = "https://github.com/rasbt/LLMs-from-scratch.git"
AUTHOR_REPO = UPSTREAM_URL[:-4]   # default: the author's public repository, linked from the pages (read-only on GitHub)
APP_ID = "llm-from-scratch-companion"
HOST = "127.0.0.1"
try:
    PORT = int(os.environ.get("LLM_COMPANION_PORT", "8765"))
except ValueError:
    PORT = 8765
if not 1024 <= PORT <= 65535:
    PORT = 8765

CFG = json.loads((ROOT / "chapters.json").read_text())
CHAPTERS = {c["id"]: c for c in CFG["chapters"]}

app = FastAPI(title="LLM from scratch: learning dashboard")


@app.middleware("http")
async def local_only(request: Request, call_next):
    # Blocks DNS-rebinding style requests: only our own host name is accepted.
    if request.headers.get("host", "") not in {f"{HOST}:{PORT}", f"localhost:{PORT}"}:
        return JSONResponse({"detail": "forbidden host"}, status_code=403)
    response = await call_next(request)
    if request.url.path.startswith("/static/") or request.url.path in {"/", "/setup"}:
        # Always re-check with the server (cheap: the file's ETag), so a restyled page
        # shows up on the next reload instead of an old cached stylesheet.
        response.headers["Cache-Control"] = "no-cache"
    return response


# ---------------------------------------------------------------- health
_health_cache = {}


def _ver(pkg):
    try:
        return md.version(pkg)
    except md.PackageNotFoundError:
        return None


def _device():
    code = ("import torch;print('cuda' if torch.cuda.is_available() else "
            "'mps' if torch.backends.mps.is_available() else 'cpu')")
    try:
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=120)
        return r.stdout.strip() or "unknown"
    except Exception:
        return "unknown"


BOOK_LOCATION = RUNS / "book-location.json"   # where the learner said their PDF is (read in place, not copied)


def _remembered_location():
    """(path, exists) of the PDF location the learner gave earlier, or (None, False)."""
    try:
        p = Path(json.loads(BOOK_LOCATION.read_text())["path"])
    except (OSError, ValueError, KeyError, TypeError):
        return None, False
    return p, p.is_file()


def _find_book():
    where, exists = _remembered_location()
    if exists:
        return where
    chosen = BOOK_DIR / "book.pdf"  # what the dashboard saves after an upload
    if chosen.is_file():
        return chosen
    for p in sorted(BOOK_DIR.glob("*.pdf")):
        return p
    p = CODE / "Build-a-large-language-models.pdf"
    return p if p.is_file() else None


def compute_health():
    py = platform.python_version()
    tok = _ver("tokenizers")
    items = []

    def add(name, ok, detail, fix=""):
        items.append({"name": name, "ok": ok, "detail": detail, "fix": fix})

    add("Python", py.startswith("3.12") or py.startswith("3.11") or py.startswith("3.10"),
        py, "Use Python 3.10 to 3.12 (TensorFlow, used in ch05-ch07, does not support 3.13+). Re-run ./setup.sh.")
    add("PyTorch", _ver("torch") is not None, _ver("torch") or "missing", "Re-run ./setup.sh")
    dev = _device() if _ver("torch") else "unknown"
    add("Compute device", dev != "unknown", {"mps": "Apple GPU (MPS)", "cuda": "NVIDIA GPU (CUDA)", "cpu": "CPU only (works, slower)"}.get(dev, dev))
    add("tiktoken", _ver("tiktoken") is not None, _ver("tiktoken") or "missing", "Re-run ./setup.sh")
    tf = _ver("tensorflow") or _ver("tensorflow-cpu")
    add("TensorFlow (loads GPT-2 weights)", tf is not None, tf or "missing", "Re-run ./setup.sh")
    add("tokenizers < 1.0", tok is not None and not tok.startswith("1."), tok or "missing",
        "pip install 'tokenizers>=0.22,<1' (1.x removed a method the Qwen3 code uses)")
    add("JupyterLab", _ver("jupyterlab") is not None, _ver("jupyterlab") or "missing", "Re-run ./setup.sh")
    add("Ollama (optional, ch07 scoring)", shutil.which("ollama") is not None,
        "installed" if shutil.which("ollama") else "not installed (optional)", "Install from ollama.com, then: ollama pull llama3")
    cli = _claude_bin()
    add("Claude Code (Ask panel, optional)", cli is not None, "installed" if cli else "not installed",
        "Install Claude Code (see Setup), sign in, then the Ask panel works.")
    book = _find_book()
    add("Book PDF (optional)", book is not None, book.name if book else "not found",
        "Use 'Choose your PDF' in the Read tab, or put your own copy in the book/ folder.")
    return items


@app.get("/api/health")
def health(refresh: bool = False):
    if refresh or "h" not in _health_cache:
        _health_cache["h"] = compute_health()
    return _health_cache["h"]


# ---------------------------------------------------------------- chapters
def _author_repo():
    """GitHub address of the code in use (its 'origin'), for the 'View on GitHub' links; the author's repo if unknown."""
    try:
        url = subprocess.run(["git", "-C", str(CODE), "remote", "get-url", "origin"], capture_output=True, text=True, timeout=5).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        url = ""
    url = re.sub(r"^git@github\.com:", "https://github.com/", url)
    m = GITHUB_URL.match(url)
    return f"https://github.com/{m.group(1)}/{m.group(2)}" if m else AUTHOR_REPO


def _chapter_sources(c):
    """The author's source files for a chapter: the library module, the chapter folder's scripts and the quick-run script."""
    found = []
    def add(label, rel):
        p = CODE / rel
        if p.is_file() and not any(f["path"] == rel for f in found):
            found.append({"label": label, "path": rel})
    add(f"{c['id']}.py (library code)", f"pkg/llms_from_scratch/{c['id']}.py")
    if c.get("quick", {}).get("script"):
        add(Path(c["quick"]["script"]).name, c["quick"]["script"])
    if c.get("script"):
        add(Path(c["script"]).name, c["script"])
    folder = Path(c["notebooks"][0]["path"]).parent if c["notebooks"] else None
    if folder and (CODE / folder).is_dir():
        for p in sorted((CODE / folder).glob("*.py")):
            if not p.name.startswith("test"):
                add(p.name, str(folder / p.name))
    return found


@app.get("/api/source")
def source_file(path: str):
    """Show one of the author's source files (read-only). Only .py/.md files inside the author's clone."""
    if not isinstance(path, str) or len(path) > 300 or "\x00" in path:
        raise HTTPException(400, "Bad path.")
    base = CODE.resolve()
    target = (CODE / path).resolve()
    if base not in target.parents or target.suffix not in (".py", ".md") or not target.is_file():
        raise HTTPException(404, "That file is not available.")
    if target.stat().st_size > 400_000:
        raise HTTPException(413, "That file is too large to show here.")
    return {"path": str(target.relative_to(base)), "text": target.read_text(encoding="utf-8", errors="replace")}


@app.get("/api/chapters")
def chapters():
    out = []
    repo = _author_repo()
    for c in CFG["chapters"]:
        out.append({
            "id": c["id"], "stage": c["stage"], "stageTitle": CFG["stages"][c["stage"]], "number": c["number"],
            "title": c["title"], "learn": c["learn"], "notes": c.get("notes", ""), "tries": c["tries"],
            "notebooks": [{"label": n["label"], "index": i} for i, n in enumerate(c["notebooks"])],
            "sources": [{**f, "github": f"{repo}/blob/main/{f['path']}"} for f in _chapter_sources(c)],
            "github": f"{repo}/tree/main/{_chapter_dir(c)}",
            "tests": [t["label"] for t in c["tests"]],
            "quick": ({"label": c["quick"]["label"], "est": c["quick"]["est"]} if c.get("quick") else None),
        })
    return out


# ---------------------------------------------------------------- jobs
JOBS = {}
HISTORY = RUNS / "history.jsonl"
LOCK = threading.Lock()


def _resolve(arg, cwd):
    if arg.startswith("--"):
        return arg
    for base in (CODE, ROOT):
        if (base / arg).exists():
            return str(base / arg)
    return str(cwd / arg)


def _commands(chapter, action):
    """Fixed command lists for a chapter and action, built only from chapters.json."""
    if action == "tests":
        cmds = []
        for t in chapter["tests"]:
            cwd = (ROOT if t["cwd"].startswith("runs/") else CODE) / t["cwd"]
            cwd.mkdir(parents=True, exist_ok=True)
            args = [_resolve(a, cwd) for a in t["args"]]
            cmds.append((t["label"], [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--tb=short", *args], cwd))
        return cmds
    if action == "quick" and chapter.get("quick"):
        q = chapter["quick"]
        cwd = RUNS / q["cwd"].split("/", 1)[1]
        cwd.mkdir(parents=True, exist_ok=True)
        return [(q["label"], [sys.executable, str(CODE / q["script"]), *q["args"]], cwd)]
    raise HTTPException(404, "unknown action")


def _summarise(action, results):
    if action == "quick":
        ok = results[0]["code"] == 0
        return ok, "The quick run finished without errors." if ok else "The quick run failed. See the details below."
    passed = failed = skipped = 0
    ok = True
    for r in results:
        last = r["output"].strip().splitlines()[-1:] or [""]
        m = {k: int(v) for v, k in re.findall(r"(\d+) (passed|failed|skipped|error|errors)", last[0])}
        passed += m.get("passed", 0)
        failed += m.get("failed", 0) + m.get("error", 0) + m.get("errors", 0)
        skipped += m.get("skipped", 0)
        if r["code"] != 0:
            ok = False
    if ok:
        return True, f"All {passed} checks passed" + (f" ({skipped} skipped)." if skipped else ".")
    return False, f"{failed} of {passed + failed} checks failed. See the details below."


def _run_job(job, cmds):
    results = []
    for label, cmd, cwd in cmds:
        job["current"] = label
        proc = subprocess.Popen(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                env={**__import__("os").environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUNBUFFERED": "1"})
        job["proc"] = proc
        buf = []
        for line in proc.stdout:
            buf.append(line)
            job["log"] += line
        proc.wait()
        results.append({"label": label, "code": proc.returncode, "output": "".join(buf)})
        job["log"] += f"\n--- {label}: exit {proc.returncode} ---\n"
    ok, summary = _summarise(job["action"], results)
    job.update(status="passed" if ok else "failed", ok=ok, summary=summary, finished=time.time(), current="")
    job.pop("proc", None)
    RUNS.mkdir(exist_ok=True)
    with LOCK, HISTORY.open("a") as f:
        f.write(json.dumps({
            "id": job["id"], "chapter": job["chapter"], "action": job["action"], "ok": ok, "summary": summary,
            "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "seconds": round(job["finished"] - job["started"], 1), "log": job["log"][-20000:],
        }) + "\n")


@app.post("/api/run/{chapter_id}/{action}")
def run(chapter_id: str, action: str):
    chapter = CHAPTERS.get(chapter_id)
    if not chapter or action not in ("tests", "quick"):
        raise HTTPException(404, "unknown chapter or action")
    for j in JOBS.values():
        if j["chapter"] == chapter_id and j["action"] == action and j["status"] == "running":
            return {"id": j["id"]}
    job = {"id": uuid.uuid4().hex[:8], "chapter": chapter_id, "action": action, "status": "running",
           "log": "", "current": "", "started": time.time()}
    JOBS[job["id"]] = job
    threading.Thread(target=_run_job, args=(job, _commands(chapter, action)), daemon=True).start()
    return {"id": job["id"]}


@app.get("/api/jobs/{job_id}")
def job_status(job_id: str):
    j = JOBS.get(job_id)
    if not j:
        raise HTTPException(404, "unknown job")
    return {k: j.get(k) for k in ("id", "chapter", "action", "status", "ok", "summary", "log", "current")}


@app.get("/api/history")
def history(chapter: str | None = None):
    if not HISTORY.exists():
        return []
    rows = [json.loads(line) for line in HISTORY.read_text().splitlines() if line.strip()]
    if chapter:
        rows = [r for r in rows if r["chapter"] == chapter]
    return rows[-30:][::-1]



# ---------------------------------------------------------------- config and setup
DEFAULT_CONFIG = {"extras": False, "upstream": "latest", "ask": True, "code": UPSTREAM_URL}
BASE_TEST_LIBS = {"pytest", "nbval"}


def load_config():
    try:
        return json.loads(CONFIG.read_text())
    except (OSError, ValueError):
        return None


def deps_ready():
    importlib.invalidate_caches()
    return (CODE / ".git").exists() and all(importlib.util.find_spec(m) for m in ("torch", "tiktoken", "jupyterlab"))


def is_ready():
    return CONFIG.exists() and deps_ready()


def _claude_bin():
    found = shutil.which("claude")
    if found:
        return found
    for p in (Path.home() / ".local/bin/claude", Path.home() / ".claude/local/claude", Path("/opt/homebrew/bin/claude"), Path("/usr/local/bin/claude")):
        if p.is_file() and os.access(p, os.X_OK):
            return str(p)
    return None


CLAUDE_INSTALL = [
    {"label": "macOS, Linux or WSL (official installer)", "cmd": "curl -fsSL https://claude.ai/install.sh | bash"},
    {"label": "Homebrew (macOS)", "cmd": "brew install --cask claude-code"},
    {"label": "npm (needs Node.js)", "cmd": "npm install -g @anthropic-ai/claude-code"},
]


def claude_status():
    """Where the learner stands with Claude Code: 'missing' (not installed), 'signin' (installed, not signed in) or 'ready'."""
    cli = _claude_bin()
    if not cli:
        return {"state": "missing", "version": None, "install": CLAUDE_INSTALL}
    version = None
    try:
        version = subprocess.run([cli, "--version"], capture_output=True, text=True, timeout=10).stdout.strip() or None
        r = subprocess.run([cli, "auth", "status"], capture_output=True, text=True, timeout=15)
        signed_in = bool(json.loads(r.stdout).get("loggedIn"))
    except (OSError, ValueError, subprocess.SubprocessError):
        signed_in = False
    return {"state": "ready" if signed_in else "signin", "version": version, "install": CLAUDE_INSTALL}


def _uv_bin():
    return shutil.which("uv") or (str(Path.home() / ".local/bin/uv") if (Path.home() / ".local/bin/uv").exists() else None)


def _req_name(line):
    return re.split(r"[ <>=!;\[#]", line.strip(), maxsplit=1)[0].lower()


def requirements_for(cfg):
    """Pinned requirement lines for the chosen setup (pure function, unit tested)."""
    lines = []
    for raw in (CODE / "requirements.txt").read_text().splitlines():
        name = _req_name(raw)
        if not name:
            continue
        lines.append(raw)
    for raw in (ROOT / "requirements-extra.txt").read_text().splitlines():
        name = _req_name(raw)
        if name and (cfg["extras"] or name in BASE_TEST_LIBS):
            lines.append(raw)
    return lines


GITHUB_URL = re.compile(r"^https://github\.com/([\w.-]+)/([\w.-]+?)(?:\.git)?/?$", re.I)


def parse_code_source(raw):
    """Where the book's code comes from: a GitHub address to clone, or the folder of a copy already on this computer.
    Returns ("url", normalised https .git address) or ("folder", absolute path as text). Blank means the author's repo."""
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        return "url", UPSTREAM_URL
    if not isinstance(raw, str) or len(raw) > 1000:
        raise HTTPException(400, "Enter a GitHub address or the path of a folder on this computer.")
    raw = raw.strip().strip("\"'")
    if re.match(r"[a-z][a-z0-9+.-]*://", raw, re.I) or raw.startswith("git@"):
        m = GITHUB_URL.match(raw)
        if not m:
            raise HTTPException(400, "Use a GitHub address such as https://github.com/rasbt/LLMs-from-scratch, "
                                     "or the path of a folder on this computer.")
        return "url", f"https://github.com/{m.group(1)}/{m.group(2)}.git"
    folder = Path(raw).expanduser()
    if not folder.is_dir():
        raise HTTPException(404, "No folder found at that path.")
    folder = folder.resolve()
    if not (folder / ".git").exists() or not (folder / "pkg" / "llms_from_scratch").is_dir() or not (folder / "ch02").is_dir():
        raise HTTPException(400, "That folder does not look like a copy of LLMs-from-scratch "
                                 "(expected its .git, ch02 and pkg/llms_from_scratch).")
    if folder == ROOT or ROOT in folder.parents and folder != CODE.resolve():
        raise HTTPException(400, "Choose a folder outside this project, or leave the default to clone into it.")
    return "folder", str(folder)


def validate_setup(body):
    if not isinstance(body, dict):
        raise HTTPException(400, "Invalid form")
    cfg = {
        "extras": body.get("extras"), "upstream": body.get("upstream"), "ask": body.get("ask"),
        "code": parse_code_source(body.get("code"))[1],
    }
    if cfg["upstream"] not in ("latest", "verified") \
            or not isinstance(cfg["extras"], bool) or not isinstance(cfg["ask"], bool):
        raise HTTPException(400, "Invalid form values")
    return cfg


SETUP = {"state": "idle", "steps": [], "log": "", "error": None}


def _run_retry(cmd, tries=2, pause=3):
    """Run a network or install command, retrying once: most failures there are temporary."""
    rc = 1
    for attempt in range(tries):
        rc = _run_logged(cmd)
        if rc == 0:
            return 0
        if attempt + 1 < tries:
            SETUP["log"] += f"Failed (exit {rc}). Trying once more...\n"
            time.sleep(pause)
    return rc


def _heal_clone():
    """Move aside a half-finished or damaged clone so a clean one can be made. Nothing is deleted."""
    if not CODE.exists() or not any(CODE.iterdir()):
        return
    ok = (CODE / ".git").exists() and subprocess.run(["git", "-C", str(CODE), "rev-parse", "HEAD"],
                                                     capture_output=True).returncode == 0
    if not ok:
        aside = CODE.with_name(f"{CODE.name}.damaged-{datetime.now().strftime('%Y%m%d-%H%M%S')}")
        CODE.rename(aside)
        SETUP["log"] += f"The author's code folder was incomplete. Moved it to {aside.name} and starting fresh.\n"


def _run_logged(cmd, cwd=ROOT):
    SETUP["log"] += "$ " + " ".join(str(c) for c in cmd) + "\n"
    proc = subprocess.Popen([str(c) for c in cmd], cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                            stdin=subprocess.DEVNULL, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    for line in proc.stdout:
        SETUP["log"] += line
    proc.wait()
    return proc.returncode


def _use_local_folder(folder):
    """Use a copy of the code that is already on this computer, in place: LLMs-from-scratch/ becomes a link to it.
    Nothing is copied, and neither the folder nor anything already at LLMs-from-scratch/ is deleted."""
    if CODE.is_symlink():
        if CODE.resolve() == folder:
            SETUP["log"] += f"Already using {folder}.\n"
            return
        CODE.unlink()
    elif CODE.exists() and (CODE.resolve() == folder or not any(CODE.iterdir())):
        if CODE.resolve() == folder:
            return
        CODE.rmdir()
    elif CODE.exists():
        aside = CODE.with_name(f"{CODE.name}.previous-{datetime.now().strftime('%Y%m%d-%H%M%S')}")
        CODE.rename(aside)
        SETUP["log"] += f"Moved the clone that was here to {aside.name} (not deleted).\n"
    CODE.symlink_to(folder, target_is_directory=True)
    SETUP["log"] += f"Using your folder {folder} where it is (not copied, not changed).\n"
    if not (CODE / "pkg" / "llms_from_scratch").is_dir():
        raise RuntimeError("That folder does not contain pkg/llms_from_scratch.")


def _setup_worker(cfg):
    def step(i, status):
        SETUP["steps"][i]["status"] = status

    try:
        # 1. the author's code: clone the repository, or use the folder the learner pointed to
        step(0, "running")
        kind, where = parse_code_source(cfg["code"])
        if kind == "folder":
            _use_local_folder(Path(where))
        else:
            if CODE.is_symlink():                       # an earlier choice of a local folder: drop only the link
                CODE.unlink()
                SETUP["log"] += "Stopped using the folder chosen earlier (it was not touched).\n"
            _heal_clone()
            if (CODE / ".git").exists():
                _run_logged(["git", "-C", CODE, "remote", "set-url", "origin", where])
                rc = _run_retry(["git", "-C", CODE, "fetch", "--quiet", "origin", "main"])
            else:
                rc = _run_retry(["git", "clone", where, CODE])
            if rc:
                raise RuntimeError("Could not download the author's code. Check your internet connection and try again.")
            verified = (ROOT / "UPSTREAM_VERIFIED").read_text().strip() if (ROOT / "UPSTREAM_VERIFIED").exists() else ""
            if cfg["upstream"] == "verified" and re.fullmatch(r"[0-9a-f]{7,40}", verified):
                rc = _run_logged(["git", "-C", CODE, "checkout", "--quiet", "--detach", verified])
            else:
                rc = _run_logged(["git", "-C", CODE, "checkout", "--quiet", "main"]) or _run_logged(["git", "-C", CODE, "merge", "--ff-only", "origin/main"])
            if rc:
                raise RuntimeError("Could not switch the author's code to the chosen version. "
                                   "If you edited files inside LLMs-from-scratch/, restore them and retry.")
        step(0, "done")

        # 2. libraries
        step(1, "running")
        uv = _uv_bin()
        if not uv:
            raise RuntimeError("uv is missing. Run ./setup.sh again (it installs uv).")
        RUNS.mkdir(exist_ok=True)
        reqfile = RUNS / "requirements-selected.txt"
        reqfile.write_text("\n".join(requirements_for(cfg)) + "\n")
        if _run_retry([uv, "pip", "install", "--python", sys.executable, "-r", reqfile, "-r", ROOT / "requirements-dashboard.txt"]) \
                or _run_retry([uv, "pip", "install", "--python", sys.executable, "-e", CODE]):
            raise RuntimeError("Installing the libraries failed. The log below shows why.")
        step(1, "done")

        # 3. check
        step(2, "running")
        check = [sys.executable, "-m", "pytest", "tests", "-q", "-p", "no:cacheprovider"]
        if _run_logged(check):
            SETUP["log"] += "The self-check failed. Reinstalling the author's package and checking once more...\n"
            _run_logged([uv, "pip", "install", "--python", sys.executable, "--reinstall", "-e", CODE])
            if _run_logged(check):
                raise RuntimeError("The install finished but the self-check failed. The log below shows why.")
        step(2, "done")

        CONFIG.write_text(json.dumps(cfg, indent=2))
        _health_cache.clear()
        SETUP["state"] = "done"
    except Exception as e:  # shown to the learner as plain text
        for st in SETUP["steps"]:
            if st["status"] == "running":
                st["status"] = "failed"
        SETUP["error"] = str(e)
        SETUP["state"] = "failed"


@app.get("/api/setup/info")
def setup_info():
    free = shutil.disk_usage(ROOT).free // (1024 ** 3)
    cli = _claude_bin()
    book = _find_book()
    return {
        "ready": is_ready(), "config": load_config() or DEFAULT_CONFIG, "configured": CONFIG.exists(),
        "python": platform.python_version(), "uv": bool(_uv_bin()), "git": bool(shutil.which("git")),
        "claude": bool(cli), "ollama": bool(shutil.which("ollama")), "book": book.name if book else None,
        "bookPath": str(book) if book else None, "authorRepo": _author_repo(),
        "code": (load_config() or {}).get("code", UPSTREAM_URL), "codeDefault": UPSTREAM_URL,
        "codeIsLink": CODE.is_symlink(),
        "freeGb": free, "verified": ((ROOT / "UPSTREAM_VERIFIED").read_text().strip()[:7]
                                      if (ROOT / "UPSTREAM_VERIFIED").exists() else None),
        "running": SETUP["state"] == "running",
    }


@app.get("/api/claude/status")
def claude_status_endpoint():
    return claude_status()


@app.get("/api/features")
def features():
    """What the dashboard should show: the Ask panel only if the learner enabled it, and in what state."""
    cfg = load_config() or DEFAULT_CONFIG
    return {"ask": bool(cfg.get("ask", True)), "claude": claude_status() if cfg.get("ask", True) else None,
            "authorRepo": _author_repo()}


@app.post("/api/setup/run")
async def setup_run(request: Request):
    body = await request.json()
    cfg = validate_setup(body)
    if SETUP["state"] == "running":
        raise HTTPException(409, "Setup is already running.")
    book = body.get("book")
    if isinstance(book, str) and book.strip():          # blank = leave the remembered book as it is
        remember_book_path(book)                        # a bad path is reported now, before anything is installed
    SETUP.update(state="running", error=None, log="", steps=[
        {"name": "Get the author's code", "status": "waiting"},
        {"name": "Install the libraries", "status": "waiting"},
        {"name": "Check that everything works", "status": "waiting"},
    ])
    threading.Thread(target=_setup_worker, args=(cfg,), daemon=True).start()
    return {"ok": True}


@app.get("/api/setup/status")
def setup_status():
    return {k: SETUP[k] for k in ("state", "steps", "log", "error")}



# ---------------------------------------------------------------- book index (text per page + outline, local only)
INDEX_DIR = RUNS / "book-index"
INDEX = {"state": "none", "done": 0, "total": 0, "error": None}
INDEX_README = (
    "This folder is a local, searchable text copy of the learner's own PDF.\n"
    "- pages/pNNNN.txt holds the text of viewer page NNNN (pages/p0072.txt is page 72 in the viewer).\n"
    "- outline.md is the book's contents list with those same page numbers.\n"
    "- book-code-map.md links each book section to the notebook cell and code that implements it.\n"
    "Search with Grep, open with Read, and cite pages as 'p. N'. Page numbers are the PDF viewer's, "
    "which differ from the numbers printed on the page.\n"
)


def _book_fingerprint(b):
    st = b.stat()
    return f"{b.name}:{st.st_size}:{int(st.st_mtime)}"


def book_index_ready():
    b = _find_book()
    try:
        return b is not None and json.loads((INDEX_DIR / "meta.json").read_text())["fingerprint"] == _book_fingerprint(b)
    except (OSError, ValueError, KeyError):
        return False


def _outline_lines(reader):
    out = []

    def walk(items, depth):
        for it in items:
            if isinstance(it, list):
                walk(it, depth + 1)
                continue
            try:
                page = reader.get_destination_page_number(it) + 1
            except Exception:
                continue
            out.append(f"{'  ' * depth}{str(it.title).strip()} (page {page})")

    walk(reader.outline, 0)
    return out


def _index_worker(b):
    try:
        from pypdf import PdfReader
        reader = PdfReader(str(b))
        n = len(reader.pages)
        INDEX["total"] = n
        tmp = INDEX_DIR.with_name("book-index.tmp")
        shutil.rmtree(tmp, ignore_errors=True)
        (tmp / "pages").mkdir(parents=True)
        for i, pg in enumerate(reader.pages, 1):
            try:
                text = (pg.extract_text() or "").strip()
            except Exception:
                text = ""
            (tmp / "pages" / f"p{i:04d}.txt").write_text(f"[viewer page {i}]\n{text}\n")
            INDEX["done"] = i
        (tmp / "outline.md").write_text("# Contents (viewer page numbers)\n\n" + "\n".join(_outline_lines(reader)) + "\n")
        (tmp / "README.md").write_text(INDEX_README)
        (tmp / "book-code-map.md").write_text(outline_lib.book_code_map(
            (tmp / "outline.md").read_text(), outline_lib.code_sections(CODE, CFG["chapters"]), CFG["chapters"]))
        (tmp / "meta.json").write_text(json.dumps({"fingerprint": _book_fingerprint(b), "pages": n}))
        shutil.rmtree(INDEX_DIR, ignore_errors=True)
        tmp.rename(INDEX_DIR)
        INDEX["state"] = "ready"
    except Exception as e:
        INDEX.update(state="failed", error=str(e)[:300])


def build_book_index():
    """Start indexing the learner's PDF in the background unless an up-to-date index exists."""
    b = _find_book()
    if not b or INDEX["state"] == "building":
        return
    if book_index_ready():
        INDEX["state"] = "ready"
        return
    INDEX.update(state="building", done=0, total=0, error=None)
    threading.Thread(target=_index_worker, args=(b,), daemon=True).start()


def book_outline_text(limit=12000):
    try:
        return (INDEX_DIR / "outline.md").read_text()[:limit]
    except OSError:
        return ""


@app.get("/api/book/index")
def book_index_status():
    """Report only. The index is built once, on the first question that uses the book."""
    if INDEX["state"] != "building":
        INDEX["state"] = "ready" if book_index_ready() else ("failed" if INDEX["state"] == "failed" else "none")
    return {**{k: INDEX[k] for k in ("state", "done", "total", "error")}, "hasBook": _find_book() is not None}


@app.get("/api/outline")
def outline_info():
    return outline_status()


@app.post("/api/outline/refresh")
def outline_refresh():
    """Regenerate the stored code outline from the current checkout (and the book map if the book is indexed)."""
    if not (CODE / ".git").exists():
        raise HTTPException(409, "Author's code is not installed.")
    refresh_code_outline()
    if book_index_ready():
        build_book_code_map()
    return outline_status()


# ---------------------------------------------------------------- ask (Claude Code CLI)
ASK_LOCK = threading.Lock()
SESSION_RE = re.compile(r"^[0-9a-fA-F-]{8,64}$")
MAX_QUESTION, MAX_PAGES, MAX_PAGE_CHARS = 8000, 12, 60000

TUTOR = (
    "You are a patient tutor for a learner working through Sebastian Raschka's book 'Build a Large Language Model "
    "(From Scratch)'. The author's code is in the current directory (read it with Read, Grep and Glob; you cannot "
    "run or change anything). Answer the learner's question using the code and any book pages they include. "
    "Explain ideas in your own words and quote at most a short phrase from the book. Point to files and line "
    "numbers when you refer to code. If the answer is not in the provided material, say so plainly instead of "
    "guessing. Format every answer in GitHub-flavored Markdown: short paragraphs, bullet lists where useful, "
    "fenced code blocks with a language tag, and a small table when comparing things. Keep answers focused."
)


def _head_short():
    return _git("log", "-1", "--format=%h").stdout.strip() if (CODE / ".git").exists() else "unknown"


def refresh_code_outline():
    """(Re)generate the stored static outline from the checkout. Run after the author's code changes."""
    text = outline_lib.generate_code_outline(CODE, CFG["chapters"], _head_short())
    OUTLINE_FILE.write_text(text)
    return text


def code_outline():
    """The stored outline (generated once, refreshed on demand). Created if the file is missing."""
    try:
        return OUTLINE_FILE.read_text()
    except OSError:
        return refresh_code_outline()


def outline_status():
    stored = outline_lib.outline_commit(OUTLINE_FILE.read_text()) if OUTLINE_FILE.exists() else None
    head = _head_short()
    return {"stored": stored, "head": head, "stale": bool(stored and head != "unknown" and stored != head)}


def build_book_code_map():
    """Match the learner's PDF contents list to notebook sections; stored next to the index (local only)."""
    try:
        pdf_outline = (INDEX_DIR / "outline.md").read_text()
    except OSError:
        return ""
    text = outline_lib.book_code_map(pdf_outline, outline_lib.code_sections(CODE, CFG["chapters"]), CFG["chapters"])
    (INDEX_DIR / "book-code-map.md").write_text(text)
    return text


def book_code_map(limit=20000):
    try:
        return (INDEX_DIR / "book-code-map.md").read_text()[:limit]
    except OSError:
        return ""


def tutor_context():
    """Static TUTOR_CONTEXT.md plus the stored code outline."""
    parts = []
    f = ROOT / "TUTOR_CONTEXT.md"
    if f.exists():
        parts.append(f.read_text())
    parts.append(code_outline())
    return "\n\n".join(parts)


def build_prompt(payload, use_book=False):
    """Validate the request and build the prompt (pure function, unit tested). Returns (prompt, session_id)."""
    q = payload.get("question")
    if not isinstance(q, str) or not q.strip() or len(q) > MAX_QUESTION:
        raise HTTPException(400, f"Write a question of up to {MAX_QUESTION} characters.")
    session = payload.get("session")
    if session is not None and not (isinstance(session, str) and SESSION_RE.match(session)):
        raise HTTPException(400, "Invalid session")
    parts = []
    chapter = payload.get("chapter")
    if chapter is not None:
        ch = CHAPTERS.get(chapter)
        if not ch:
            raise HTTPException(400, "Unknown chapter")
        nbs = "; ".join(f"{n['label']}: {n['path']}" for n in ch["notebooks"])
        parts.append(f"The learner is working on Chapter {ch['number']}, \"{ch['title']}\". "
                     f"Its notebooks (paths relative to the current directory): {nbs}. "
                     f"Look there first when the question is about the chapter's code.")
    if use_book:
        hint = (f"The learner's book is indexed as text in {INDEX_DIR} (read-only): pages/pNNNN.txt is viewer page NNNN, "
                f"outline.md is the contents list. Search it with Grep and open pages with Read to find passages relevant "
                f"to the question, and cite them as 'p. N'. Explain in your own words.")
        if session is None:
            outline = book_outline_text()
            if outline:
                hint += "\n\nThe book's contents (viewer page numbers):\n" + outline
            mapping = book_code_map()
            if mapping:
                hint += "\n\n" + mapping
        parts.append(hint)
    pages = payload.get("pages") or []
    if not isinstance(pages, list) or len(pages) > MAX_PAGES:
        raise HTTPException(400, f"Include at most {MAX_PAGES} book pages.")
    total = 0
    page_blocks = []
    for pg in pages:
        if not (isinstance(pg, dict) and isinstance(pg.get("page"), int) and isinstance(pg.get("text"), str)):
            raise HTTPException(400, "Invalid page data")
        total += len(pg["text"])
        page_blocks.append(f"--- book page {pg['page']} ---\n{pg['text']}")
    if total > MAX_PAGE_CHARS:
        raise HTTPException(413, "The selected pages are too long. Choose fewer pages.")
    if page_blocks:
        parts.append("Pages from the learner's own copy of the book (page numbers as shown in the viewer):\n\n" + "\n\n".join(page_blocks))
    parts.append("Question:\n" + q.strip())
    return "\n\n".join(parts), session


def _friendly_cli_error(text):
    t = (text or "").lower()
    if "not logged in" in t or "/login" in t or "authentication" in t or "unauthorized" in t:
        return "Claude Code is not signed in. Open a terminal, run `claude auth login`, then ask again."
    if "usage limit" in t or "rate limit" in t or "limit reached" in t:
        return "Your Claude usage limit was reached. Try again later: " + (text or "")[:200]
    return (text or "Claude Code reported an error.")[:500]


def ask_events(prompt, session, add_dirs=()):
    """Run `claude -p` read-only in the author's code folder and yield SSE-ready dicts."""
    cli = _claude_bin()
    if not cli:
        yield {"t": "error", "message": "Claude Code is not installed. Install it from claude.com/claude-code, sign in, and try again."}
        return
    cmd = [cli, "-p", "--output-format", "stream-json", "--verbose", "--include-partial-messages",
           "--tools", "Read,Grep,Glob", "--strict-mcp-config", "--setting-sources", "",
           "--permission-mode", "dontAsk", "--max-turns", "10", "--append-system-prompt", TUTOR + "\n\n" + tutor_context()]
    if os.environ.get("ASK_MODEL"):
        cmd += ["--model", os.environ["ASK_MODEL"]]
    for d in add_dirs:
        cmd += ["--add-dir", str(d)]
    if session:
        cmd += ["--resume", session]
    proc = subprocess.Popen(cmd, cwd=CODE, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    killer = threading.Timer(600, proc.kill)
    killer.start()
    try:
        proc.stdin.write(prompt)
        proc.stdin.close()
        got_result = False
        for line in proc.stdout:
            try:
                e = json.loads(line)
            except ValueError:
                continue
            kind = e.get("type")
            if kind == "system" and e.get("subtype") == "init":
                yield {"t": "session", "id": e.get("session_id")}
            elif kind == "stream_event":
                ev = e.get("event", {})
                if ev.get("type") == "content_block_start" and ev.get("content_block", {}).get("type") == "text":
                    yield {"t": "block"}
                elif ev.get("type") == "content_block_delta" and ev.get("delta", {}).get("type") == "text_delta":
                    yield {"t": "delta", "text": ev["delta"]["text"]}
            elif kind == "assistant":
                for b in e.get("message", {}).get("content", []):
                    if b.get("type") == "tool_use":
                        inp = b.get("input", {})
                        detail = inp.get("file_path") or inp.get("pattern") or inp.get("path") or ""
                        yield {"t": "tool", "name": b.get("name"), "detail": str(detail).replace(str(CODE) + "/", "")[:120]}
            elif kind == "result":
                got_result = True
                if e.get("is_error"):
                    yield {"t": "error", "message": _friendly_cli_error(e.get("result"))}
                else:
                    yield {"t": "done"}
        proc.wait()
        if not got_result:
            yield {"t": "error", "message": _friendly_cli_error(proc.stderr.read())}
    finally:
        killer.cancel()
        if proc.poll() is None:
            proc.kill()


@app.post("/api/ask")
async def ask(request: Request):
    payload = await request.json()
    build_prompt(payload, False)  # validates the whole request before anything starts
    want_book = payload.get("book") is True and _find_book() is not None
    if not ASK_LOCK.acquire(blocking=False):
        raise HTTPException(429, "Claude is still answering the previous question.")

    def sse(ev):
        return f"data: {json.dumps(ev)}\n\n"

    def stream():
        try:
            use_book = False
            if want_book:
                if not book_index_ready():  # one-time step: index the PDF and build the book-to-code map
                    yield sse({"t": "status", "message": "Indexing your book (one time only)..."})
                    build_book_index()
                    deadline, last = time.time() + 300, -1
                    while INDEX["state"] == "building" and time.time() < deadline:
                        time.sleep(1)
                        if INDEX["done"] != last:
                            last = INDEX["done"]
                            yield sse({"t": "status", "message": f"Indexing your book (one time only)... page {INDEX['done']} of {INDEX['total']}"})
                use_book = book_index_ready()
                if not use_book:
                    yield sse({"t": "status", "message": "The book could not be indexed, so I will answer from the code only."})
            prompt, session = build_prompt(payload, use_book)
            for ev in ask_events(prompt, session, [INDEX_DIR] if use_book else ()):
                yield sse(ev)
        finally:
            ASK_LOCK.release()

    return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})


# ---------------------------------------------------------------- author's code (upstream)
def _git(*args, timeout=60):
    return subprocess.run(["git", "-C", str(CODE), *args], capture_output=True, text=True, timeout=timeout)


@app.get("/api/upstream")
def upstream_status(fetch: bool = True):
    """Compare the local clone with the author's GitHub repo."""
    if not (CODE / ".git").exists():
        return {"state": "missing", "message": "Author's code is not installed. Run ./setup.sh."}
    if fetch:
        f = _git("fetch", "--quiet", "origin", "main")
        if f.returncode != 0:
            return {"state": "offline", "message": "Could not reach GitHub, so sync status is unknown."}
    behind = int(_git("rev-list", "--count", "HEAD..origin/main").stdout.strip() or 0)
    ahead = int(_git("rev-list", "--count", "origin/main..HEAD").stdout.strip() or 0)
    dirty = bool(_git("status", "--porcelain", "--untracked-files=no").stdout.strip())
    head = _git("log", "-1", "--format=%h %ad", "--date=short").stdout.strip()
    state = "diverged" if ahead else "behind" if behind else "current"
    msg = {"current": f"Up to date with the author's repo ({head}).",
           "behind": f"{behind} new commits from the author are available (you have {head}).",
           "diverged": "Your copy has local commits the author's repo does not have. Update it manually."}[state]
    return {"state": state, "behind": behind, "ahead": ahead, "dirty": dirty, "head": head, "message": msg}


@app.post("/api/upstream/update")
def upstream_update():
    st = upstream_status(fetch=True)
    if st["state"] != "behind":
        return st
    if st["dirty"]:
        raise HTTPException(409, "Files inside LLMs-from-scratch/ were edited. Experiments belong in your copy under my-work/, "
                                 "then restore the clone with: git -C LLMs-from-scratch checkout -- .")
    r = _git("merge", "--ff-only", "origin/main")
    if r.returncode != 0:
        raise HTTPException(409, r.stderr.strip() or "Update failed")
    _health_cache.clear()
    refresh_code_outline()          # keep the stored outline and the book map in step with the new code
    if book_index_ready():
        build_book_code_map()
    return upstream_status(fetch=False)


# ---------------------------------------------------------------- jupyter
_jupyter = {}


def _free_port():
    with socket.socket() as s:
        s.bind((HOST, 0))
        return s.getsockname()[1]


@app.get("/api/whoami")
def whoami():
    """Lets a new start recognise a previous dashboard of this project (and only that) on the port."""
    return {"app": APP_ID, "pid": os.getpid(), "root": str(ROOT)}


# ---------------------------------------------------------------- start-up self-healing
def _port_in_use(port=None):
    s = socket.socket()
    s.settimeout(0.5)
    try:
        return s.connect_ex((HOST, port or PORT)) == 0
    finally:
        s.close()


def _pid_command(pid):
    """The command line of a live process, or '' if it is gone (a zombie counts as gone)."""
    r = subprocess.run(["ps", "-p", str(pid), "-o", "stat=,command="], capture_output=True, text=True)
    stat, _, cmd = r.stdout.strip().partition(" ")
    return "" if not stat or stat.startswith("Z") else cmd.strip()


def _stop_pid(pid, wait=8.0):
    """SIGTERM, then SIGKILL if it does not exit. Returns True when the process is gone."""
    try:
        os.kill(pid, 15)
    except ProcessLookupError:
        return True
    end = time.time() + wait
    while time.time() < end:
        if not _pid_command(pid):
            return True
        time.sleep(0.2)
    try:
        os.kill(pid, 9)
    except ProcessLookupError:
        return True
    time.sleep(0.5)
    return not _pid_command(pid)


def _previous_dashboard():
    """The pid of an earlier dashboard of this project holding the port, or None for anything else."""
    import urllib.request
    try:
        with urllib.request.urlopen(f"http://{HOST}:{PORT}/api/whoami", timeout=2) as r:
            who = json.loads(r.read())
    except Exception:
        return None
    pid = who.get("pid") if isinstance(who, dict) else None
    if who.get("app") != APP_ID or not isinstance(pid, int) or pid == os.getpid():
        return None
    return pid if "server.py" in _pid_command(pid) else None


def preflight():
    """Clear leftovers of an earlier run. Stops only this project's own processes, never an unknown one.
    Returns False (with a plain explanation) when the port belongs to some other program."""
    pidfile = RUNS / "jupyter.pid"
    try:
        old = int(pidfile.read_text())
        cmd = _pid_command(old)
        if "jupyterlab" in cmd and str(ROOT) in cmd:
            print(f"Stopping a leftover notebook server (pid {old}).")
            _stop_pid(old)
        pidfile.unlink(missing_ok=True)
    except (OSError, ValueError):
        pass
    if not _port_in_use():
        return True
    pid = _previous_dashboard()
    if pid is None:
        print(f"Port {PORT} is used by another program, so the dashboard cannot start there.\n"
              f"Close that program, or use another port:  LLM_COMPANION_PORT={PORT + 1} ./start.sh")
        return False
    print(f"The dashboard is already running (pid {pid}). Stopping it and starting a fresh one.")
    if not _stop_pid(pid):
        print(f"Could not stop pid {pid}. Close it yourself and try again.")
        return False
    for _ in range(40):
        if not _port_in_use():
            return True
        time.sleep(0.25)
    print(f"Port {PORT} is still busy after stopping the old dashboard.")
    return False


def _ensure_jupyter():
    p = _jupyter.get("proc")
    if p and p.poll() is None:
        return _jupyter
    port, token = _free_port(), secrets.token_urlsafe(24)
    RUNS.mkdir(exist_ok=True)
    MY_WORK.mkdir(exist_ok=True)  # Jupyter sees only the learner's own copies, never the author's folder
    log = (RUNS / "jupyter.log").open("w")
    proc = subprocess.Popen(
        [sys.executable, "-m", "jupyterlab", "--no-browser", f"--ServerApp.ip={HOST}", f"--port={port}",
         f"--IdentityProvider.token={token}", f"--ServerApp.root_dir={MY_WORK}"],
        cwd=MY_WORK, stdout=log, stderr=subprocess.STDOUT)
    _jupyter.update(proc=proc, port=port, token=token)
    (RUNS / "jupyter.pid").write_text(str(proc.pid))
    for _ in range(60):
        try:
            socket.create_connection((HOST, port), timeout=0.5).close()
            break
        except OSError:
            time.sleep(0.5)
    return _jupyter


@atexit.register
def _stop_jupyter():
    p = _jupyter.get("proc")
    if p and p.poll() is None:
        p.terminate()
    (RUNS / "jupyter.pid").unlink(missing_ok=True)


def _chapter_dir(chapter):
    return Path(chapter["notebooks"][0]["path"]).parent


def ensure_my_copy(chapter):
    """Copy a chapter's code folder into my-work/ once (never overwrites), so the author's clone is never edited."""
    src, dst = CODE / _chapter_dir(chapter), MY_WORK / chapter["id"]
    if not src.is_dir():
        raise HTTPException(409, "Author's code not found. Run ./setup.sh first.")
    if not dst.exists():
        MY_WORK.mkdir(exist_ok=True)
        shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__", ".ipynb_checkpoints"))
    return dst


@app.post("/api/notebook/{chapter_id}/{index}")
def open_notebook(chapter_id: str, index: int):
    """Open a notebook from the learner's own copy (made on first use). The author's files are never opened for editing."""
    chapter = CHAPTERS.get(chapter_id)
    if not chapter or not (0 <= index < len(chapter["notebooks"])):
        raise HTTPException(404, "unknown notebook")
    name = Path(chapter["notebooks"][index]["path"]).name
    mine = ensure_my_copy(chapter) / name
    if not mine.is_file():
        raise HTTPException(409, "Notebook not found in your copy.")
    j = _ensure_jupyter()
    return {"url": f"http://{HOST}:{j['port']}/lab/tree/{chapter_id}/{name}?token={j['token']}"}


# ---------------------------------------------------------------- book
READING_POSITION = RUNS / "reading-position.json"   # where the learner stopped reading, per book


def _book_key(b):
    try:
        return f"{b.resolve()}|{b.stat().st_size}"
    except OSError:
        return None


def _saved_position(b):
    try:
        data = json.loads(READING_POSITION.read_text())
    except (OSError, ValueError):
        return None
    pos = data.get(_book_key(b)) if isinstance(data, dict) and b else None
    return pos if isinstance(pos, dict) else None


@app.get("/api/book/status")
def book_status():
    b = _find_book()
    where, exists = _remembered_location()
    return {"found": b is not None, "name": b.name if b else None, "path": str(b) if b else None,
            "missing": str(where) if where and not exists else None, "position": _saved_position(b) if b else None}


@app.post("/api/book/position")
async def book_position(request: Request):
    """Remember the page (and zoom) where the learner stopped, so reopening the dashboard resumes there."""
    b = _find_book()
    if not b:
        raise HTTPException(404, "No book yet.")
    body = await request.json()
    try:
        page, zoom = int(body["page"]), float(body.get("zoom", 1))
    except (KeyError, TypeError, ValueError):
        raise HTTPException(400, "Send a page number.")
    if not (1 <= page <= 100000 and 0.5 <= zoom <= 3):
        raise HTTPException(400, "Page or zoom out of range.")
    try:
        data = json.loads(READING_POSITION.read_text())
        data = data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        data = {}
    data[_book_key(b)] = {"page": page, "zoom": zoom}
    RUNS.mkdir(exist_ok=True)
    READING_POSITION.write_text(json.dumps(data))
    return {"ok": True}


MAX_BOOK_BYTES = 300 * 1024 * 1024


def _save_book(data: bytes):
    if not data.startswith(b"%PDF"):
        raise HTTPException(400, "That file is not a PDF.")
    if len(data) > MAX_BOOK_BYTES:
        raise HTTPException(413, "PDF is larger than 300 MB.")
    BOOK_DIR.mkdir(exist_ok=True)
    (BOOK_DIR / "book.pdf").write_bytes(data)
    BOOK_LOCATION.unlink(missing_ok=True)
    INDEX["state"] = "none"  # indexed once, on the first question that uses the book
    return {"ok": True, "bytes": len(data)}


@app.post("/api/book/upload")
async def book_upload(request: Request):
    """Save the learner's own PDF into book/ (git-ignored). Only real PDFs, size-capped."""
    return _save_book(await request.body())


def remember_book_path(raw):
    """Validate a PDF location (a path or file:// link on this computer) and remember it. The file is read in place."""
    if not isinstance(raw, str) or not raw.strip() or len(raw) > 2000:
        raise HTTPException(400, "Enter the path of the PDF on this computer, for example ~/Downloads/book.pdf")
    raw = raw.strip().strip("\"'")
    if re.match(r"https?://", raw, re.I):
        raise HTTPException(400, "Web links are not supported. Download the PDF you own first, then give its path here.")
    if raw.lower().startswith("file://"):
        from urllib.parse import unquote, urlparse
        raw = unquote(urlparse(raw).path)
    src = Path(raw).expanduser()
    if not src.is_file() or src.suffix.lower() != ".pdf":
        raise HTTPException(404, "No PDF file found at that path.")
    size = src.stat().st_size
    if size > MAX_BOOK_BYTES:
        raise HTTPException(413, "PDF is larger than 300 MB.")
    with src.open("rb") as f:
        if f.read(4) != b"%PDF":
            raise HTTPException(400, "That file is not a PDF.")
    RUNS.mkdir(exist_ok=True)
    BOOK_LOCATION.write_text(json.dumps({"path": str(src.resolve())}))
    INDEX["state"] = "none"  # indexed once, on the first question that uses the book
    return {"ok": True, "path": str(src.resolve()), "bytes": size}


@app.post("/api/book/path")
async def book_from_path(request: Request):
    """Remember where the learner's PDF is on this computer. It is read in place."""
    body = await request.json()
    return remember_book_path(body.get("path") if isinstance(body, dict) else None)


@app.get("/api/book")
def book():
    b = _find_book()
    if not b:
        raise HTTPException(404, "no PDF found")
    return FileResponse(b, media_type="application/pdf")


@app.get("/")
def index():
    page = "index.html" if is_ready() else "setup.html"
    return FileResponse(ROOT / "static" / page)


@app.get("/setup")
def setup_page():
    return FileResponse(ROOT / "static" / "setup.html")


app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")

if __name__ == "__main__":
    if "--refresh-outline" in sys.argv:
        refresh_code_outline()
        print(f"Wrote {OUTLINE_FILE.name} from the author's code at {_head_short()}")
        raise SystemExit(0)
    if not preflight():
        raise SystemExit(2)  # 2 = a person must act; start.sh does not retry
    print(f"\n  Dashboard is running.  Open it here:  http://{HOST}:{PORT}\n  (Ctrl+C to stop)\n", flush=True)
    uvicorn.run(app, host=HOST, port=PORT, log_level="warning")
