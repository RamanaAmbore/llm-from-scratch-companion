# Companion tests for the dashboard's server logic (no network, no Claude usage: `claude` is faked).
import json
import stat
import sys
from pathlib import Path

import pytest
from fastapi import HTTPException

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import server  # noqa: E402


def test_every_chapter_references_existing_files():
    for c in server.CFG["chapters"]:
        for nb in c["notebooks"]:
            assert (server.CODE / nb["path"]).is_file(), nb["path"]
        for t in c["tests"]:
            for a in t["args"]:
                if not a.startswith("--"):
                    assert (server.CODE / a).exists() or (server.ROOT / a).exists() or (server.CODE / t["cwd"] / a).exists(), a


def test_requirements_cover_all_chapters():
    base = server.requirements_for({"extras": False})
    extra = server.requirements_for({"extras": True})
    names = lambda lines: {server._req_name(x) for x in lines}  # noqa: E731
    assert any(n.startswith("tensorflow") for n in names(base))  # chapters 5-7 always supported
    assert {"torch", "tiktoken", "jupyterlab", "pytest"} <= names(base)
    assert "transformers" not in names(base) and "transformers" in names(extra)


@pytest.mark.parametrize("bad", [
    None, {}, {"extras": "yes", "upstream": "latest", "ask": True},
        {"extras": True, "upstream": "../../etc", "ask": True},
])
def test_setup_form_rejects_bad_values(bad):
    with pytest.raises(HTTPException):
        server.validate_setup(bad)


def test_setup_form_accepts_good_values():
    good = {"extras": False, "upstream": "verified", "ask": True}
    assert server.validate_setup(good) == {**good, "code": server.UPSTREAM_URL}   # blank code = the author's repo


def test_prompt_validation():
    for bad in [{}, {"question": ""}, {"question": "x" * 9000}, {"question": "hi", "chapter": "nope"},
                {"question": "hi", "session": "../../x"}, {"question": "hi", "pages": [{"page": 1}]},
                {"question": "hi", "pages": [{"page": i, "text": "t"} for i in range(1, 30)]},
                {"question": "hi", "pages": [{"page": 1, "text": "x" * 70000}]}]:
        with pytest.raises(HTTPException):
            server.build_prompt(bad)


def test_prompt_contents():
    prompt, session = server.build_prompt({"question": "What is attention?", "chapter": "ch03",
                                           "session": "0c2605f4-7d9a-4f2b-bed9-872cdab79b91",
                                           "pages": [{"page": 72, "text": "some page text"}]})
    assert "Chapter 3" in prompt and "ch03/01_main-chapter-code/ch03.ipynb" in prompt
    assert "--- book page 72 ---" in prompt and "some page text" in prompt
    assert prompt.rstrip().endswith("What is attention?") and session.startswith("0c2605f4")


def test_tutor_context_is_generated_from_the_real_checkout():
    ctx = server.tutor_context()
    assert "Chapter 4" in ctx and "gpt.py" in ctx and "llms_from_scratch" in ctx


def _fake_claude(tmp_path, lines):
    script = tmp_path / "claude"
    script.write_text("#!/usr/bin/env python3\nimport sys\nsys.stdin.read()\n" +
                      "".join(f"print({json.dumps(json.dumps(l))})\n" for l in lines))
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    return str(script)


def test_ask_events_stream_mapping(tmp_path, monkeypatch):
    stream = [
        {"type": "system", "subtype": "init", "session_id": "abc12345"},
        {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Read", "input": {"file_path": str(server.CODE / "ch03/x.py")}}]}},
        {"type": "stream_event", "event": {"type": "content_block_start", "content_block": {"type": "text"}}},
        {"type": "stream_event", "event": {"type": "content_block_delta", "delta": {"type": "text_delta", "text": "Hello"}}},
        {"type": "result", "subtype": "success", "is_error": False, "result": "Hello"},
    ]
    monkeypatch.setattr(server, "_claude_bin", lambda: _fake_claude(tmp_path, stream))
    ev = list(server.ask_events("q", None))
    assert [e["t"] for e in ev] == ["session", "tool", "block", "delta", "done"]
    assert ev[1]["detail"] == "ch03/x.py" and ev[3]["text"] == "Hello"


def test_ask_events_reports_not_signed_in(tmp_path, monkeypatch):
    stream = [{"type": "result", "subtype": "success", "is_error": True, "result": "Not logged in · Please run /login"}]
    monkeypatch.setattr(server, "_claude_bin", lambda: _fake_claude(tmp_path, stream))
    ev = list(server.ask_events("q", None))
    assert ev[-1]["t"] == "error" and "signed in" in ev[-1]["message"]


def test_ask_events_without_claude_installed(monkeypatch):
    monkeypatch.setattr(server, "_claude_bin", lambda: None)
    ev = list(server.ask_events("q", None))
    assert ev[0]["t"] == "error" and "not installed" in ev[0]["message"]


def test_host_header_guard_and_fixed_commands():
    # the only runnable actions are the ones named in chapters.json
    for cid, c in server.CHAPTERS.items():
        for action in ("tests", "quick"):
            if action == "quick" and not c.get("quick"):
                continue
            assert server._commands(c, action)
    with pytest.raises(HTTPException):
        server._commands(server.CHAPTERS["ch02"], "quick")


import outline as outline_lib  # noqa: E402


def test_code_outline_is_stored_and_from_real_files():
    text = server.code_outline()  # reads CODE_OUTLINE.md (creates it if missing)
    assert server.OUTLINE_FILE.exists()
    assert "class GPTModel" in text and "class MultiHeadAttention" in text and "Bonus folders" in text
    assert "pkg/llms_from_scratch" in text
    assert "\\n" not in text  # real newlines, not escaped ones
    assert outline_lib.outline_commit(text)


def test_notebook_sections_use_the_books_numbers():
    secs = outline_lib.code_sections(server.CODE, server.CFG["chapters"])
    assert "class CausalAttention" in secs["3.5.3"]["defs"]
    assert secs["3.5.3"]["nb"] == "ch03/01_main-chapter-code/ch03.ipynb"
    assert any("GPTModel" in d for d in secs["4.6"]["defs"]) or any("GPTModel" in d for d in secs["4.7"]["defs"])


def test_book_code_map_links_pdf_sections_to_code():
    secs = outline_lib.code_sections(server.CODE, server.CFG["chapters"])
    pdf = ("# Contents\n\n3 Coding attention mechanisms (page 72)\n"
           "  3.5.3 Implementing a compact causal attention class (page 102)\n  9.9 Not in the code (page 300)\n")
    text = outline_lib.book_code_map(pdf, secs, server.CFG["chapters"])
    assert "Chapter 3 Coding attention mechanisms (book p. 72) -> ch03/01_main-chapter-code/" in text
    assert "3.5.3 Implementing a compact causal attention class (book p. 102) -> ch03/01_main-chapter-code/ch03.ipynb, cell" in text
    assert "class CausalAttention" in text and "9.9" not in text and "1 sections matched" in text


def test_prompt_uses_the_stored_book_map(tmp_path, monkeypatch):
    (tmp_path / "outline.md").write_text("# Contents\n\n3 Coding attention mechanisms (page 72)\n")
    (tmp_path / "book-code-map.md").write_text("# Book to code map\n- 3.5.3 Causal attention (book p. 102) -> ch03.ipynb, cell 87\n")
    monkeypatch.setattr(server, "INDEX_DIR", tmp_path)
    first, _ = server.build_prompt({"question": "Explain masking"}, use_book=True)
    assert "pages/pNNNN.txt" in first and "Coding attention mechanisms (page 72)" in first and "3.5.3 Causal attention (book p. 102)" in first
    follow, _ = server.build_prompt({"question": "More", "session": "abc12345"}, use_book=True)
    assert "Coding attention mechanisms (page 72)" not in follow  # outline and map are sent once per conversation
    none, _ = server.build_prompt({"question": "No book"}, use_book=False)
    assert "pages/pNNNN.txt" not in none


def test_published_outline_contains_no_book_material():
    text = server.OUTLINE_FILE.read_text()
    assert "(page " not in text and "book p." not in text and "viewer page" not in text


def test_gitignore_keeps_book_material_out_of_the_repo():
    lines = {ln.strip() for ln in (ROOT / ".gitignore").read_text().splitlines()}
    assert {"*.pdf", "book/", "runs/", "my-work/", "LLMs-from-scratch/", "config.json"} <= lines


def test_requirements_txt_lists_everything():
    def names(path):
        return {server._req_name(x) for x in path.read_text().splitlines() if server._req_name(x)}
    allnames = names(server.ROOT / "requirements.txt")
    sources = [server.ROOT / "requirements-dashboard.txt", server.ROOT / "requirements-extra.txt"]
    if (server.CODE / "requirements.txt").exists():
        sources.append(server.CODE / "requirements.txt")
    for src in sources:
        missing = names(src) - allnames
        assert not missing, f"requirements.txt is missing {sorted(missing)} from {src.name}"


# ---- self-healing start-up -------------------------------------------------------------------
import socket as _socket  # noqa: E402
import subprocess as _sp  # noqa: E402
import sys as _sys  # noqa: E402
import threading as _th  # noqa: E402
from http.server import BaseHTTPRequestHandler, HTTPServer  # noqa: E402


def _listener(handler=None):
    """A throwaway local server standing in for 'some other program' on a port."""
    h = handler or type("H", (BaseHTTPRequestHandler,), {"do_GET": lambda s: (s.send_response(200), s.end_headers(), s.wfile.write(b"hi")),
                                                         "log_message": lambda *a: None})
    srv = HTTPServer((server.HOST, 0), h)
    _th.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def test_whoami_identifies_this_project(client_fixture=None):
    who = server.whoami()
    assert who["app"] == server.APP_ID and who["pid"] > 0


def test_preflight_never_touches_an_unknown_program(monkeypatch, capsys):
    other = _listener()
    try:
        monkeypatch.setattr(server, "PORT", other.server_address[1])
        assert server.preflight() is False
        assert "used by another program" in capsys.readouterr().out
        assert _socket.create_connection((server.HOST, other.server_address[1]), timeout=1)  # still alive
    finally:
        other.shutdown()


def test_previous_dashboard_needs_matching_identity_and_command(monkeypatch):
    victim = _sp.Popen([_sys.executable, "-c", "import time; time.sleep(60)", "server.py"])
    try:
        body = json.dumps({"app": server.APP_ID, "pid": victim.pid}).encode()
        H = type("H", (BaseHTTPRequestHandler,), {
            "do_GET": lambda s: (s.send_response(200), s.send_header("Content-Type", "application/json"), s.end_headers(), s.wfile.write(body)),
            "log_message": lambda *a: None})
        fake = _listener(H)
        monkeypatch.setattr(server, "PORT", fake.server_address[1])
        assert server._previous_dashboard() == victim.pid          # right app id and a server.py command line
        monkeypatch.setattr(server, "APP_ID", "something-else")
        assert server._previous_dashboard() is None                 # a different app is never touched
        fake.shutdown()
    finally:
        victim.kill()


def test_stop_pid_ends_a_process():
    p = _sp.Popen([_sys.executable, "-c", "import time; time.sleep(60)"])
    assert server._stop_pid(p.pid) is True
    assert p.wait(timeout=5) is not None


def test_clone_without_git_is_moved_aside_not_deleted(tmp_path, monkeypatch):
    broken = tmp_path / "LLMs-from-scratch"
    broken.mkdir()
    (broken / "half.txt").write_text("partial download")
    monkeypatch.setattr(server, "CODE", broken)
    server._heal_clone()
    assert not broken.exists()
    kept = list(tmp_path.glob("LLMs-from-scratch.damaged-*"))
    assert len(kept) == 1 and (kept[0] / "half.txt").exists()


def test_a_good_clone_is_left_alone():
    before = server.CODE.exists() and (server.CODE / ".git").exists()
    server._heal_clone()
    assert (server.CODE / ".git").exists() == before


def test_port_comes_from_the_environment_with_safe_fallback():
    assert 1024 <= server.PORT <= 65535


# ---- adding the book by file path ------------------------------------------------------------
import asyncio  # noqa: E402


class _Req:
    def __init__(self, body):
        self._b = body

    async def json(self):
        return self._b


def _from_path(path):
    return asyncio.run(server.book_from_path(_Req({"path": path})))


def test_book_path_is_remembered_and_read_in_place(tmp_path, monkeypatch):
    monkeypatch.setattr(server, "BOOK_DIR", tmp_path / "book")
    monkeypatch.setattr(server, "RUNS", tmp_path / "runs")
    monkeypatch.setattr(server, "BOOK_LOCATION", tmp_path / "runs" / "book-location.json")
    pdf = tmp_path / "mine.pdf"
    pdf.write_bytes(b"%PDF-1.7 fake")
    assert _from_path(str(pdf))["ok"]
    assert server._find_book() == pdf.resolve()                      # used where it is
    assert not (tmp_path / "book").exists()                           # nothing copied
    assert server.book_status()["path"] == str(pdf.resolve())
    assert _from_path(pdf.as_uri())["ok"]                             # file:// links work too
    pdf.unlink()                                                      # the file moves away
    st = server.book_status()
    assert st["found"] is False and st["missing"] == str(pdf.resolve())  # remembered, but reported missing


def test_uploading_replaces_a_remembered_location(tmp_path, monkeypatch):
    monkeypatch.setattr(server, "BOOK_DIR", tmp_path / "book")
    monkeypatch.setattr(server, "RUNS", tmp_path / "runs")
    monkeypatch.setattr(server, "BOOK_LOCATION", tmp_path / "runs" / "book-location.json")
    elsewhere = tmp_path / "old.pdf"
    elsewhere.write_bytes(b"%PDF-1.7 old")
    _from_path(str(elsewhere))
    server._save_book(b"%PDF-1.7 uploaded")
    assert server._find_book() == tmp_path / "book" / "book.pdf"


@pytest.mark.parametrize("bad", ["", "   ", "https://example.com/book.pdf", "/no/such/file.pdf", None, 5])
def test_book_path_rejects_bad_input(bad, tmp_path, monkeypatch):
    monkeypatch.setattr(server, "BOOK_DIR", tmp_path / "book")
    monkeypatch.setattr(server, "BOOK_LOCATION", tmp_path / "runs" / "book-location.json")
    with pytest.raises(HTTPException):
        _from_path(bad)


def test_book_path_rejects_non_pdf_content_and_names(tmp_path, monkeypatch):
    monkeypatch.setattr(server, "BOOK_DIR", tmp_path / "book")
    monkeypatch.setattr(server, "RUNS", tmp_path / "runs")
    monkeypatch.setattr(server, "BOOK_LOCATION", tmp_path / "runs" / "book-location.json")
    fake = tmp_path / "notes.pdf"
    fake.write_text("not a pdf")
    other = tmp_path / "secret.txt"
    other.write_bytes(b"%PDF-but-wrong-extension")
    for p in (fake, other):
        with pytest.raises(HTTPException):
            _from_path(str(p))
    assert not (tmp_path / "runs" / "book-location.json").exists()


# --------------------------------------------------------------- source viewer
def test_every_chapter_lists_its_library_source():
    for c in server.CFG["chapters"]:
        paths = [f["path"] for f in server._chapter_sources(c)]
        assert f"pkg/llms_from_scratch/{c['id']}.py" in paths, c["id"]


def test_source_viewer_serves_only_author_py_and_md_files():
    ok = server.source_file("pkg/llms_from_scratch/ch03.py")
    assert ok["path"] == "pkg/llms_from_scratch/ch03.py" and "class" in ok["text"]
    for bad in ("../server.py", "pkg/../../server.py", "/etc/passwd",
                "ch03/01_main-chapter-code/ch03.ipynb", "pkg/llms_from_scratch", "nope.py"):
        with pytest.raises(HTTPException) as e:
            server.source_file(bad)
        assert e.value.status_code in (400, 404), bad


# --------------------------------------------------------------- reading position
def test_reading_position_is_remembered_per_book(tmp_path, monkeypatch):
    import asyncio
    pdf = tmp_path / "b.pdf"
    pdf.write_bytes(b"%PDF-1.4 test")
    monkeypatch.setattr(server, "READING_POSITION", tmp_path / "pos.json")
    monkeypatch.setattr(server, "RUNS", tmp_path)
    monkeypatch.setattr(server, "_find_book", lambda: pdf)

    class Req:
        def __init__(self, body): self._b = body
        async def json(self): return self._b

    assert server._saved_position(pdf) is None
    asyncio.run(server.book_position(Req({"page": 42, "zoom": 1.15})))
    assert server._saved_position(pdf) == {"page": 42, "zoom": 1.15}
    other = tmp_path / "c.pdf"
    other.write_bytes(b"%PDF-1.4 another, bigger book")
    assert server._saved_position(other) is None
    for bad in ({"page": 0}, {"page": "x"}, {"page": 5, "zoom": 9}, {}):
        with pytest.raises(HTTPException):
            asyncio.run(server.book_position(Req(bad)))


def test_jupyter_sees_only_the_learners_copies(tmp_path, monkeypatch):
    """JupyterLab is rooted at my-work/, so the author's folder is not even listed in its file browser."""
    seen = {}

    class FakeProc:
        pid = 1234
        def poll(self): return None

    def fake_popen(cmd, **kw):
        seen["cmd"], seen["cwd"] = cmd, kw.get("cwd")
        return FakeProc()

    monkeypatch.setattr(server, "MY_WORK", tmp_path / "my-work")
    monkeypatch.setattr(server, "RUNS", tmp_path / "runs")
    monkeypatch.setattr(server.subprocess, "Popen", fake_popen)
    monkeypatch.setattr(server.socket, "create_connection", lambda *a, **k: type("S", (), {"close": lambda s: None})())
    monkeypatch.setattr(server, "_jupyter", {})
    server._ensure_jupyter()
    assert f"--ServerApp.root_dir={tmp_path / 'my-work'}" in seen["cmd"]
    assert Path(seen["cwd"]) == tmp_path / "my-work" and (tmp_path / "my-work").is_dir()
    assert not any("LLMs-from-scratch" in part for part in seen["cmd"])


# --------------------------------------------------------------- setup: book, Claude, GitHub links
def test_claude_status_states(monkeypatch):
    import subprocess
    monkeypatch.setattr(server, "_claude_bin", lambda: None)
    assert server.claude_status()["state"] == "missing" and server.claude_status()["install"]

    monkeypatch.setattr(server, "_claude_bin", lambda: "/x/claude")

    def run(signed_in):
        def fake(cmd, **kw):
            out = "2.1 (Claude Code)" if "--version" in cmd else json.dumps({"loggedIn": signed_in})
            return subprocess.CompletedProcess(cmd, 0, stdout=out, stderr="")
        return fake

    monkeypatch.setattr(server.subprocess, "run", run(False))
    assert server.claude_status()["state"] == "signin"
    monkeypatch.setattr(server.subprocess, "run", run(True))
    assert server.claude_status()["state"] == "ready"

    def boom(*a, **k):
        raise subprocess.TimeoutExpired("claude", 1)
    monkeypatch.setattr(server.subprocess, "run", boom)
    assert server.claude_status()["state"] == "signin"      # installed but unreadable: ask them to sign in, never crash


def test_features_hide_ask_when_disabled(monkeypatch):
    monkeypatch.setattr(server, "load_config", lambda: {"extras": False, "upstream": "latest", "ask": False})
    f = server.features()
    assert f["ask"] is False and f["claude"] is None
    assert f["authorRepo"] == "https://github.com/rasbt/LLMs-from-scratch"


def test_setup_run_rejects_a_bad_book_path_before_installing(tmp_path, monkeypatch):
    import asyncio
    monkeypatch.setattr(server, "RUNS", tmp_path)
    monkeypatch.setattr(server, "BOOK_LOCATION", tmp_path / "loc.json")
    started = []
    monkeypatch.setattr(server.threading, "Thread", lambda *a, **k: started.append(1) or type("T", (), {"start": lambda s: None})())

    class Req:
        def __init__(self, b): self.b = b
        async def json(self): return self.b

    good = {"upstream": "latest", "extras": False, "ask": True}
    for bad in ("https://example.com/book.pdf", str(tmp_path / "missing.pdf")):
        with pytest.raises(HTTPException):
            asyncio.run(server.setup_run(Req({**good, "book": bad})))
    assert not started and not (tmp_path / "loc.json").exists()
    pdf = tmp_path / "b.pdf"
    pdf.write_bytes(b"%PDF-1.4 x")
    asyncio.run(server.setup_run(Req({**good, "book": str(pdf)})))
    assert started and json.loads((tmp_path / "loc.json").read_text())["path"] == str(pdf.resolve())
    server.SETUP["state"] = "idle"


def test_chapters_link_to_the_authors_github():
    for c in server.chapters():
        assert c["github"].startswith("https://github.com/rasbt/LLMs-from-scratch/tree/main/ch")
        for f in c["sources"]:
            assert f["github"] == f"https://github.com/rasbt/LLMs-from-scratch/blob/main/{f['path']}"


# --------------------------------------------------------------- where the book's code comes from
def _fake_code_copy(root):
    (root / ".git").mkdir(parents=True)
    (root / "ch02").mkdir()
    (root / "pkg" / "llms_from_scratch").mkdir(parents=True)
    return root


def test_code_source_blank_means_the_authors_repo():
    assert server.parse_code_source("") == ("url", server.UPSTREAM_URL)
    assert server.parse_code_source(None) == ("url", server.UPSTREAM_URL)


@pytest.mark.parametrize("given", ["https://github.com/rasbt/LLMs-from-scratch", "https://github.com/rasbt/LLMs-from-scratch/",
                                   "https://github.com/rasbt/LLMs-from-scratch.git"])
def test_code_source_accepts_github_addresses(given):
    assert server.parse_code_source(given) == ("url", "https://github.com/rasbt/LLMs-from-scratch.git")


@pytest.mark.parametrize("bad", ["https://evil.example/x/y", "ftp://github.com/a/b", "https://github.com/onlyowner",
                                 "git@gitlab.com:a/b.git", "/no/such/folder", "x" * 2000])
def test_code_source_rejects_other_addresses(bad):
    with pytest.raises(HTTPException):
        server.parse_code_source(bad)


def test_code_source_folder_must_look_like_the_repo(tmp_path):
    plain = tmp_path / "plain"
    plain.mkdir()
    with pytest.raises(HTTPException):
        server.parse_code_source(str(plain))
    good = _fake_code_copy(tmp_path / "copy")
    assert server.parse_code_source(str(good)) == ("folder", str(good.resolve()))


def test_using_a_local_folder_links_it_and_deletes_nothing(tmp_path, monkeypatch):
    mine = _fake_code_copy(tmp_path / "mine")
    (mine / "README.md").write_text("keep me")
    code = tmp_path / "proj" / "LLMs-from-scratch"
    code.mkdir(parents=True)
    (code / "old.txt").write_text("an earlier clone")
    monkeypatch.setattr(server, "CODE", code)
    monkeypatch.setitem(server.SETUP, "log", "")
    server._use_local_folder(mine.resolve())
    assert code.is_symlink() and code.resolve() == mine.resolve()
    assert (mine / "README.md").read_text() == "keep me"                       # their folder untouched
    asides = list((tmp_path / "proj").glob("LLMs-from-scratch.previous-*"))
    assert len(asides) == 1 and (asides[0] / "old.txt").exists()                 # the old clone was moved, not deleted
    server._use_local_folder(mine.resolve())                                    # running it again changes nothing
    assert code.is_symlink() and len(list((tmp_path / "proj").glob("LLMs-from-scratch.previous-*"))) == 1


def test_pages_and_static_files_are_revalidated():
    from fastapi.testclient import TestClient
    client = TestClient(server.app, base_url=f"http://{server.HOST}:{server.PORT}")
    # a restyled page must show up on reload, not stay stale in the browser cache
    for path in ("/static/app.css", "/", "/setup"):
        assert client.get(path).headers.get("cache-control") == "no-cache"
