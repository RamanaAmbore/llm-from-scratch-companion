# LLM from scratch: learning companion

A local web app for working through **[Build a Large Language Model (From Scratch)](https://www.manning.com/books/build-a-large-language-model-from-scratch)** by **Sebastian Raschka**. It handles the setup, the testing and the housekeeping, so you can spend your time on the ideas: read the book, run the author's notebooks, check your work, and ask questions, all in one window.

> **Unofficial companion, built by Ramana R. Ambore.** All credit for the book and the code goes to **Sebastian Raschka**. `./setup.sh` clones the author's code from [rasbt/LLMs-from-scratch](https://github.com/rasbt/LLMs-from-scratch) (Apache 2.0) and this project adds a setup form, tests and a learning dashboard on top. **It contains neither the book nor the author's code.** See [NOTICE](NOTICE).

![Code page with the Ask panel](docs/screenshots/learn.png)

## Contents

- [What you get](#what-you-get)
- [Requirements](#requirements)
- [Quick start](#quick-start)
- [What setup does](#what-setup-does)
- [Using the dashboard](#using-the-dashboard)
- [The Ask panel](#the-ask-panel)
- [Keeping in sync with the author](#keeping-in-sync-with-the-author)
- [If something goes wrong](#if-something-goes-wrong)
- [Where things live](#where-things-live)
- [Safety and privacy](#safety-and-privacy)
- [Configuration](#configuration)
- [Running the tests](#running-the-tests)
- [Known issues](#known-issues)
- [Credits and license](#credits-and-license)

## What you get

| | |
|---|---|
| **Setup form** | A first-run page asks three short questions and only then installs everything for chapters 2 to 7, with live progress. Nothing large is installed before you answer. |
| **Book** | A PDF reader for *your own copy* of the book: contents list, search, zoom, and your place remembered. You tell it once where your PDF is on your computer and it remembers the location. |
| **Code** | One card per chapter (2 to 7): a plain-language health check of your setup, notebooks that open in JupyterLab from **your own editable copy**, **Run checks** with clear pass or fail results, a **Quick run** of the whole finetuning pipeline for chapters 6 and 7, "Try changing this" ideas, and run history. |
| **Ask** | Ask about the code or the book and get formatted Markdown answers from Claude. It reads the author's code itself, searches an index of your book, and cites pages and files. |
| **One window, two pages** | Two menu items, **Read** (the book) and **Code** (the author's code, chapter by chapter). The **Ask** panel sits on the right of *both* pages and is the same panel on each, so a conversation carries over when you switch. Drag the divider to set the widths, or collapse either side to a thin bar with its **«** or **»** arrow so the other takes the whole window, PDF included. Your layout is remembered. See [The two pages and the Ask panel](#the-two-pages-and-the-ask-panel). |
| **Always current** | The dashboard compares your copy of the author's code with GitHub and updates it with one click. |
| **Self-healing start** | Running `./setup.sh` or `./start.sh` again repairs a broken Python environment, replaces an earlier dashboard that is still running, and restarts the dashboard if it crashes. |

<p>
<img src="docs/screenshots/setup-form.png" width="49%" alt="Setup form">
<img src="docs/screenshots/ask-answer.png" width="49%" alt="Ask panel">
</p>

## Requirements

| Needed | Notes |
|---|---|
| macOS or Linux | Windows is not supported yet. |
| `git` | macOS: `xcode-select --install`. |
| Internet on first setup | To clone the author's code and download Python packages. |
| About 3 GB of free disk | PyTorch, TensorFlow and JupyterLab. About 1 GB more if you tick the optional extra libraries. |
| [Claude Code](https://claude.com/claude-code) (optional) | Only for the **Ask** panel. Install it, then run `claude` once in a terminal to sign in. |
| A copy of the book as a PDF (optional) | Only for **Read** and for book-aware answers in **Ask**. You must have your own copy; see [Safety and privacy](#safety-and-privacy). |
| [Ollama](https://ollama.com) (optional) | Only for the optional scoring step in chapter 7. |

You do **not** need to install Python yourself. `./setup.sh` installs [uv](https://docs.astral.sh/uv/) if it is missing and uses it to create a Python 3.12 environment. Python 3.12 is used on purpose: TensorFlow, needed in chapters 5 to 7 to read OpenAI's GPT-2 weights, does not support 3.13 or newer.

## Quick start

```bash
git clone https://github.com/RamanaAmbore/llm-from-scratch-companion.git
cd llm-from-scratch-companion
./setup.sh
```

1. `./setup.sh` creates a small Python environment (`.venv/`), starts the dashboard and opens your browser. The terminal prints the link: **http://127.0.0.1:8765**.
2. Until setup is done, the browser shows **only the Setup page**. Answer its four parts and press **Start setup**.
3. When setup finishes, the dashboard opens with two pages, **Read** (the book) and **Code**, and the **Ask** panel beside them.

Next time, just run `./start.sh` (same thing; `./setup.sh` also works). Press **Ctrl+C** in the terminal to stop the dashboard.

## What setup does

**Setup is the one place where things get installed or changed**, and it is safe to run again (it only does what is missing). The dashboard itself never installs anything. The page has four parts and a help section:

1. **Your copy of the book** (optional). Enter where your PDF is on this computer. It is checked, remembered and read in place (nothing is copied or uploaded). Leave it blank to add it later on the Read page. Web links are not supported.
2. **The book's code.** One field: the repository to **clone** (default [`rasbt/LLMs-from-scratch`](https://github.com/rasbt/LLMs-from-scratch), the author's), or the **folder of a copy already on this computer**. A GitHub address is cloned into `LLMs-from-scratch/` and checked out at your chosen version (*Latest from GitHub*, recommended, or *the version this project was last verified with*, `UPSTREAM_VERIFIED`). A folder path is used where it is: `LLMs-from-scratch/` becomes a link to it, nothing is copied, and nothing already there is deleted (an earlier clone is moved aside). A folder must be a git copy of the repository (`.git`, `ch02`, `pkg/llms_from_scratch`). Without this code there is nothing to run, so this part is needed.
3. **Libraries.** Everything chapters 2 to 7 need ([`requirements.txt`](requirements.txt), plus the author's package) goes into the project's own `.venv/`, then the project's own tests check it. Optional extra: the libraries for the author's bonus tests (about 1 GB).
4. **Claude, for the Ask panel** (optional). Tick or untick **Show the Ask panel**. The page shows whether Claude Code is installed and signed in. If it is not installed, it shows the install commands with **Copy** buttons (the dashboard does not run the installer for you), then `claude auth login`, and it re-checks by itself when you come back to the page or press **Check again**.

A **Need help?** section answers the common problems (git or uv missing, disk space, "No PDF file found", an interrupted install, Claude not installed).

The checks run before anything is installed: a book path or code folder that does not exist, or a repository address that is not on GitHub, is reported straight away. Setup then runs three steps and shows the log: get the author's code, install the libraries, check that everything works.

You can open the page again any time (**Setup** in the menu bar) and change your choices.

## Using the dashboard

### The two pages and the Ask panel

| Where | What it is | What you do there |
|---|---|---|
| **Read** (menu) | A reader for *your own copy* of the PDF. | Read it, search it, jump to a chapter. **This is where you tell the dashboard where your PDF is** (see [Adding your book](#adding-your-book)). |
| **Code** (menu) | The author's code, chapter by chapter (2 to 7). | Open notebooks from your own editable copy, press **Run checks** or **Quick run**, and see what passes. |
| **Ask** (panel on the right of both pages) | A question box answered by Claude. | Ask about the code or the book and get formatted answers that cite files and pages. Needs Claude Code (see [The Ask panel](#the-ask-panel)). |

**Resizing.** Read and Code take turns in the same left-hand slot, and Ask is the shared panel on the right. Drag the divider between them to change the widths (double-click it to reset to an even split; with the divider focused, the left and right arrow keys also work). The PDF refits as you drag, and the width is remembered.

**The header.** Click the title for a short description of what the tool is, or the author's name (Ramana R. Ambore) for a short bio with a link to ramanaambore.me. Both open as popups on every page, and the byline also links to this companion's repository.

**Screen sizes.** The layout adapts from small laptops (about 1024 px wide) to large monitors. On wide screens the interface text scales up (12% from 1800 px, 30% from 2300 px; the PDF keeps its own zoom), and on small or short screens the header and panels get tighter. Nothing scrolls sideways at any size.

**Showing one side or both.** There are no side bars. Two arrows in the menu bar are always there. From the two-side view, **«** hides the left side (Ask fills the window) and **»** hides Ask (the book or code fills the window); from a one-side view the opposite arrow brings the second side back, and the arrow with nothing left to do is dimmed. Dragging the divider to either edge does the same. One side always stays open, and your choice is remembered. **Setup** (right of the menu) reopens the setup form. On a first visit with no PDF the dashboard opens on **Code**.

### Code

Every chapter card also has a **View on GitHub** link to that chapter's folder in the author's repository, and the source viewer links each file the same way. The repository address is built in, so these links work from the first run.

Each chapter card has a **Source code (read-only)** row: buttons that open the author's `.py` files for that chapter (the library module, plus scripts in the chapter folder) in a viewer inside the dashboard, with line numbers. **Ask Claude about this file** opens the Ask panel with that chapter selected and a starter question. Only `.py` and `.md` files inside the author's folder can be shown.

Each chapter card has:

- **Notebooks**: open a notebook in JupyterLab in a new browser tab. On first use the chapter's folder is copied into `my-work/`, and JupyterLab is rooted at `my-work/`, so its file browser shows only your copies and cannot reach the author's folder, and notebooks always open from **that copy**, so you can edit and experiment freely and the author's files are never touched. Delete a folder in `my-work/` to start that chapter over.
- **Run checks**: runs the chapter's tests (this project's chapter checks, the author's library tests, and, for chapters 2 and 3, the chapter notebook top to bottom). You get one line such as "All 8 checks passed (1 skipped)", with the full output under *Technical details*.
- **Quick run** (chapters 6 and 7): runs the author's whole finetuning script in a small test mode, to prove the pipeline works end to end without hours of training.
- **Try changing this**: small experiments to try in your copy of the notebook.
- **Run history**: your recent runs, with pass or fail and duration.
- **Read this chapter**: opens the book at the chapter's first page.

The **Is my setup OK?** box at the top checks Python, PyTorch, the compute device (Apple GPU, NVIDIA GPU or CPU), TensorFlow, JupyterLab and the optional tools, and says exactly what to do about anything missing.

The chapters are grouped in the book's three stages, each with its own colour: **foundations** (chapters 2 to 4), **pretraining** (chapter 5) and **finetuning** (chapters 6 and 7).

### Book

#### Adding your book

The book is copyrighted and is not included, so until you add it the **Read** page shows a **Where is your copy of the book?** card. It appears only while no PDF is in place; once you have added one it never asks again. Four ways to add it:

- **In Setup** (part 1): enter the location there, and the Read page opens with the book already shown.

- **Choose a PDF file** (small link at the bottom of the card): pick the file in your browser (a copy is saved in `book/` on this computer).
- **Give its location** (recommended): type or paste the file's path on this computer, for example `~/Downloads/Build-a-large-language-model.pdf` (a `file://` link also works), and press **Open book**. The dashboard **remembers the location** and reads the file where it is, with no copy. The Read page shows the location with a **Change** link, and if the file moves it asks for the new location.
- **Drop it in the folder**: put the PDF in `book/` next to this project and reload.

Web links (`https://...`) are not supported: download the PDF you own first. Nothing is uploaded anywhere: the file stays on your computer. To use a different book, click the book's file name in the menu bar (it opens the same location field) and add it the same way.

#### Reading

Load your PDF to read in the browser. Its controls (Contents, page, zoom, search and the file name) sit in the menu bar while Read is active and are hidden on Code. You get a contents list taken from the PDF itself, continuous scrolling (all pages in one long column, drawn as you scroll, with the page number following your position), page jumps, text search, and zoom. Pages fill the full width of the pane by default (**Fit**) and refit when you resize the window or hide the Ask panel; **+** and **-** zoom from there, and clicking the zoom label returns to **Fit**. Your place (page and zoom) is remembered by the dashboard itself, per book, so reopening it, even from another browser, resumes where you stopped. The Ask panel stays beside it; hide Ask with the **»** arrow and the book takes the whole window.

![Code and Ask side by side](docs/screenshots/side-by-side.png)

## The Ask panel

The Ask panel appears when you leave **Show the Ask panel** ticked in Setup. If Claude Code is not installed or not signed in yet, the panel itself says so and shows the next step (install command, then `claude auth login`), re-checking when you return to the tab. Untick it in Setup and the panel is hidden entirely.

Ask uses **[Claude Code](https://claude.com/claude-code)**, which you install and sign in to yourself. No API key is needed or stored here, and your own Claude settings, memory and instructions are **not** used: the tutor is given only the project context described below.

**What Claude can do.** It runs read-only (`Read`, `Grep`, `Glob`) inside the author's code folder. It cannot change files, run commands or use other tools. Each question runs for at most 10 tool steps, and one question is answered at a time.

**What Claude is given.**

- **Project context** ([`TUTOR_CONTEXT.md`](TUTOR_CONTEXT.md)): how the book and the code are organised, common points of confusion, and how to answer.
- **A code outline** ([`CODE_OUTLINE.md`](CODE_OUTLINE.md)): chapters, scripts, classes and functions, bonus folders, and every notebook section with the book's own section numbers. It is stored in the repo, generated from the author's code, and refreshed on demand (see below).
- **Your book, indexed once.** The first question that uses the book builds, on your computer, a page-by-page text index, the contents list, and a **book-to-code map** that links each section of the book to the notebook cell and the classes that implement it. This happens once; later questions reuse it. The map is rebuilt when you use **Update now** or **Refresh outline** in the dashboard.

**Using it.** Pick a chapter, optionally tick **Search the whole book** or **Also include page(s)**, and ask. Answers stream in as Markdown with headings, tables and copyable code blocks, and cite files and pages (for example "section 3.5.3, p. 102, `CausalAttention` at `pkg/llms_from_scratch/ch03.py:52`"). Follow-up questions keep the conversation; **New conversation** starts fresh. Answers are sanitised before they are displayed.

![Ask panel](docs/screenshots/ask-answer.png)

When Claude Code is not installed yet, the panel explains what to do instead:

![Ask panel asking for Claude Code](docs/screenshots/ask-missing.png)

**Refreshing the outline.** When the author's code changes, use **Refresh outline** on the Code page (it appears when the outline is out of date), or run `python server.py --refresh-outline`. **Update now** does it for you, and `./update.sh` refreshes the outline too.

## Keeping in sync with the author

- **Update now** (on the Code page) or `./update.sh` fetches the author's repository, fast-forwards your copy to the latest `main`, reinstalls the libraries, refreshes the code outline (and, with **Update now**, the book map), re-runs the checks, and records the verified commit in `UPSTREAM_VERIFIED`.
- The author's folder is **never edited by this project**: notebooks open from your copy in `my-work/`, run outputs go to `runs/`, and the companion's own files live at the repo root. Updates therefore fast-forward cleanly. If you edit files inside `LLMs-from-scratch/` yourself, the dashboard refuses to update and tells you how to restore them.

## If something goes wrong

Starting is designed to repair itself, so the first step for most problems is simply to run `./start.sh` again.

| What happened | What the start script does |
|---|---|
| The Python environment (`.venv/`) is missing, broken or the wrong version | Rebuilds it with Python 3.12. |
| The dashboard from an earlier run is still running | Recognises it as this project's own dashboard, stops it, and starts a fresh one. |
| The dashboard crashes | Restarts it, up to twice. Ctrl+C always stops it for good. |
| A leftover notebook server from an earlier run | Stops it. |
| Something **else** is using port 8765 | Leaves that program alone and tells you so. Use another port: `LLM_COMPANION_PORT=8766 ./start.sh`. It never kills a program it did not start. |
| A package download fails | Retries once; if the internet is down but the packages are already installed it carries on. |

During **setup**, failed downloads and installs are retried once, a half-finished clone of the author's code is moved aside (to `LLMs-from-scratch.damaged-<time>/`, never deleted) and cloned again, and a failed self-check triggers a reinstall of the author's package and one more check.

More specific cases:

- **A health item shows a red cross.** Its line says what to do; usually "Re-run `./setup.sh`".
- **Ask says Claude Code is missing or not signed in.** Install it, run `claude` once in a terminal, and try again.
- **Update refuses because the clone was edited.** Run `git -C LLMs-from-scratch checkout -- .` and use `my-work/` for experiments.
- **Start over completely.** Stop the dashboard, delete `.venv/`, `LLMs-from-scratch/` and `config.json`, and run `./setup.sh`. Your `book/` and `my-work/` folders are not touched unless you delete them.

## Where things live

```
llm-from-scratch-companion/
├── setup.sh · start.sh · update.sh   bootstrap, start (self-healing), and sync scripts
├── server.py · outline.py            the dashboard (FastAPI) and the outline / book-map logic
├── static/                           the pages (vanilla JS, vendored pdf.js, marked and DOMPurify)
├── chapters.json                     chapters, notebooks, checks and quick runs: the only things the dashboard can run
├── requirements.txt                  every library needed, in one file
├── CODE_OUTLINE.md · TUTOR_CONTEXT.md   project context given to Claude in the Ask panel
├── UPSTREAM_VERIFIED                 the author's commit this project was last verified against
├── tests/                            companion tests (chapters 2 and 3, and the dashboard's own logic)
├── docs/screenshots/                 the images in this README
│
├── LLMs-from-scratch/                the author's code (cloned by setup; git-ignored; never edited)
├── book/                             your PDF (git-ignored)
├── my-work/                          your editable notebook copies (git-ignored)
├── runs/                             run history, the local book index and book-to-code map (git-ignored)
└── config.json · .venv/              your setup choices and the Python environment (git-ignored)
```

## Safety and privacy

- **The dashboard listens on `127.0.0.1` only** and rejects requests for any other host name.
- **It runs only the fixed commands in `chapters.json`.** The browser sends a chapter id and an action, never a path or a command.
- **Jupyter** starts on a random port with a random token.
- **The book is copyrighted** by Manning Publications Co. and the author, and is **not included**. `.gitignore` excludes PDFs (`*.pdf`, `*.PDF`, `*.epub`, `*.mobi`) and the `book/` folder, so it cannot be committed by accident. Use your own legitimate copy and check Manning's terms for your use.
- **The book index and the book-to-code map are built on your computer** from your PDF, stored in git-ignored folders, and never committed or uploaded by this project.
- **What Claude reads** from the index to answer a question becomes part of that conversation under **your** Claude sign-in, like pasting a passage into Claude. The tutor is told to explain in its own words and quote at most a short phrase.
- The committed `CODE_OUTLINE.md` contains only the structure of the author's open-source code (a test checks it has no book content).
- No credentials are stored by this project.

## Configuration

| Setting | How | Default |
|---|---|---|
| Port | `LLM_COMPANION_PORT=8766 ./start.sh` | `8765` |
| Model used by Ask | `ASK_MODEL=<model> ./start.sh` (any name Claude Code accepts) | Claude Code's default |
| Your setup choices | the **Setup** link, stored in `config.json` | latest code, no extras, Ask on |

## Running the tests

```bash
.venv/bin/python -m pytest tests -q
```

These are the companion's own tests: the dashboard's logic (setup form validation, prompts, the code outline and book-to-code map, the Claude Code event stream with a stand-in `claude`, the self-healing start-up checks, file-reference checks for `chapters.json`) and the chapter 2 and 3 checks. The author's own tests are run from the Code page (**Run checks**) or directly, for example `pytest LLMs-from-scratch/pkg`.

## Known issues

- Two Llama 3 tests in the author's package (`test_llama3.py::test_model_variants`) compare randomly initialised output with hard-coded token IDs and fail with recent PyTorch. They are not tied to any chapter button.
- One of the author's bonus tests (`ch05/03_bonus_pretraining_on_gutenberg/tests.py`) downloads books and can run for a very long time, so it is not part of any check.
- Chapters 5 to 7 download GPT-2 weights and datasets the first time, and full finetuning is slow on a laptop. That is what **Quick run** is for.
- Windows is not supported yet.

<details><summary>More screenshots</summary>

![Chapter card](docs/screenshots/chapter-card.png)
![Book pane with the right panel hidden](docs/screenshots/read.png)

</details>

## Credits and license

- **This companion: Ramana R. Ambore** ([@RamanaAmbore](https://github.com/RamanaAmbore)).
- **The book and the code: Sebastian Raschka.** *Build a Large Language Model (From Scratch)*, Manning Publications, and [rasbt/LLMs-from-scratch](https://github.com/rasbt/LLMs-from-scratch) (Apache 2.0). Please support the author by buying the book.
- Front-end libraries bundled in `static/vendor/`, each with its license: [pdf.js](https://mozilla.github.io/pdf.js/) (Apache 2.0), [marked](https://marked.js.org/) (MIT), [DOMPurify](https://github.com/cure53/DOMPurify) (Apache 2.0 / MPL 2.0).
- The original code in this repository is licensed under Apache 2.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE).
