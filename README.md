# LLM from scratch: learning dashboard

A local web app for working through **[Build a Large Language Model (From Scratch)](https://www.manning.com/books/build-a-large-language-model-from-scratch)** by Sebastian Raschka, so you can spend your time on the ideas instead of the tooling.

> **Unofficial companion.** All credit for the book and the code goes to **Sebastian Raschka**. `setup.sh` clones the author's code from [rasbt/LLMs-from-scratch](https://github.com/rasbt/LLMs-from-scratch) (Apache 2.0) and this project adds a setup form, tests, and a learning dashboard on top. It contains neither the book nor the author's code. See [NOTICE](NOTICE).

![Learn tab](docs/screenshots/learn.png)

## What you get

| | |
|---|---|
| **Setup form** | A first-run page asks a few questions (latest or verified author code, extra libraries for the bonus tests, your PDF, the Ask tab) and only then installs everything for chapters 2 to 7, with live progress. |
| **Read** | A PDF reader for *your own copy* of the book: contents, search, and your place remembered. |
| **Learn** | A health check in plain language; one click opens a notebook in JupyterLab from **your own copy** (made on first use under `my-work/`, so the author's files are never edited); **Run checks** with pass or fail results; a **Quick run** of the whole finetuning pipeline for chapters 6 and 7; "Try changing this" ideas; run history. |
| **Ask** | Ask about the code or the book and get formatted Markdown answers from Claude. It reads the author's code itself, searches an index of your book, and cites pages and files. |
| **Read + Learn / Read + Ask** | The book next to the code or the questions. **Read this chapter** jumps to the chapter using the PDF's own contents list. |
| **Always current** | The dashboard compares your copy of the author's code with GitHub and updates it with one click, then refreshes the code outline. |

<p>
<img src="docs/screenshots/ask-answer.png" width="49%" alt="Ask tab">
<img src="docs/screenshots/setup-form.png" width="49%" alt="Setup form">
</p>

## Quick start (macOS or Linux)

```bash
git clone https://github.com/RamanaAmbore/llm-from-scratch-companion.git
cd llm-from-scratch-companion
./setup.sh      # installs a tiny bootstrap, opens http://127.0.0.1:8765 and shows the setup form
```

Answer the form and press **Start setup**. Later, `./start.sh` opens the dashboard again.

Python 3.12 is used on purpose: TensorFlow, needed in chapters 5 to 7 to read OpenAI's GPT-2 weights, does not support 3.13 or newer.

## The Ask tab

Ask uses **[Claude Code](https://claude.com/claude-code)**, which you install and sign in to yourself (run `claude` once in a terminal). No API key is needed or stored here, and your personal Claude settings and memory are not used.

- Claude runs **read-only** (`Read`, `Grep`, `Glob`) inside the author's code folder. It cannot change files or run commands.
- It is given a **code outline** ([`CODE_OUTLINE.md`](CODE_OUTLINE.md)): chapters, scripts, classes and functions, bonus folders, and every notebook section with the book's own section numbers. The outline is stored in the repo and refreshed when the author's code changes (**Refresh outline** in the dashboard, or `python server.py --refresh-outline`).
- When you supply your PDF, your **first question that uses the book** indexes it once on your computer: the text of each page, the contents list, and a **book-to-code map** that matches each section of the contents to the notebook cell and the classes that implement it. Later questions reuse it.
- Follow-up questions keep the conversation. Answers are rendered as sanitized Markdown with tables and copyable code blocks.

### Copyright and privacy

- The book is copyrighted by Manning Publications Co. and the author and is **not included**. Use your own legitimate copy and check Manning's terms for your use.
- The book index and the book-to-code map are built **on your computer** from your PDF and stored in git-ignored folders (`runs/`, `book/`). They are never committed or uploaded by this project.
- What Claude reads from the index to answer a question becomes part of that conversation under **your** Claude sign-in, like pasting a passage into Claude. The tutor is told to explain in its own words and quote at most a short phrase.
- The committed `CODE_OUTLINE.md` contains only the structure of the author's open-source code (a test checks that it has no book content).

## Keeping in sync with the author

- **Update now** in the Learn tab, or `./update.sh`, fast-forwards the author's code to the latest `main`, reinstalls libraries for your chosen setup, refreshes the code outline, re-runs the checks, and records the verified commit in `UPSTREAM_VERIFIED`.
- The setup form can instead pin the commit this project was last verified with.
- The author's folder is never edited by this project, so updates never conflict. Notebooks always open from your own copy in `my-work/`.

## Notes

- The dashboard listens on `127.0.0.1` only and runs only the fixed commands listed in `chapters.json`.
- Chapters 5 to 7 download GPT-2 weights and datasets the first time, and full finetuning is slow on a laptop. Ollama is optional (chapter 7 scoring).
- Known issue: two Llama 3 tests in the author's package (`test_llama3.py::test_model_variants`) compare randomly initialised outputs with hard-coded token IDs and fail with recent PyTorch. They are not tied to any chapter button.
- Windows is not supported yet.

## Layout

| Path | What it is |
|---|---|
| `server.py`, `outline.py`, `static/` | the dashboard, the outline and book-map logic, the pages |
| `chapters.json` | chapters, notebooks, checks and quick runs (the only things the dashboard can run) |
| `CODE_OUTLINE.md`, `TUTOR_CONTEXT.md` | project context given to Claude: the stored code outline and the tutoring notes |
| `tests/` | companion tests (chapters 2 and 3, and the dashboard's own logic) |
| `requirements.txt` | every library needed, in one file (the dashboard, the author's code, and the test libraries); `setup.sh` installs these for you |
| `setup.sh`, `start.sh`, `update.sh` | bootstrap, start and sync scripts |
| `UPSTREAM_VERIFIED` | the author's commit this project was last verified against |
| `LLMs-from-scratch/` | the author's code (cloned by setup, git-ignored) |
| `book/`, `runs/`, `my-work/`, `config.json` | your PDF, book index and run history, your notebook copies, your setup choices (all git-ignored) |

<details><summary>More screenshots</summary>

![Chapter card](docs/screenshots/chapter-card.png)
![Read + Learn](docs/screenshots/side-by-side.png)

</details>

## License

The original code here is Apache 2.0 (see [LICENSE](LICENSE) and [NOTICE](NOTICE)). The book is copyrighted by Manning Publications Co. and Sebastian Raschka.
