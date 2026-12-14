# AI-Based-Student-Study-Assistant

**Folio** is a Python study assistant for selectable-text PDFs. A student can simplify notes, ask questions, reveal flashcard answers and try practice questions before seeing worked answers. Each result includes the excerpts sent to the model for comparison.

The lab version runs on one computer. Python extracts the text with `pypdf` and sends selected excerpts to a pretrained model through Ollama. There is no training step, cloud AI API, database or front-end build.

## Run the lab demo

1. Install [Python](https://www.python.org/downloads/) 3.11 or later and [Ollama](https://ollama.com/download). Start Ollama. For local-only operation set `OLLAMA_NO_CLOUD=1` **on the Ollama process** and restart Ollama. See [Ollama's local-only setting](https://docs.ollama.com/faq#how-do-i-disable-ollamas-cloud-features). If using the desktop app, set the variable in your user environment, quit Ollama completely and reopen it.
2. [Download the source ZIP](https://github.com/Midoriya121/AI-Based-Student-Study-Assistant/archive/refs/heads/main.zip), extract it, and open a terminal in the folder containing `app.py`.
3. In Windows PowerShell, run these commands. The first setup needs internet for the packages and the [Qwen 2.5 3B model](https://ollama.com/library/qwen2.5:3b) download, around 1.9 GB.

```powershell
ollama pull qwen2.5:3b
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

On Linux or macOS, use `python3 -m venv .venv` and replace `.\.venv\Scripts\python.exe` with `.venv/bin/python`.

4. Open [http://127.0.0.1:8000](http://127.0.0.1:8000). Select the connection button to check Ollama. On later runs, start Ollama and repeat just the last command. Stop Python with Ctrl+C.

**Troubleshooting** — If `python` opens the Microsoft Store, install Python and reopen the terminal, or use `py` to create the environment. If the model is missing, compare `ollama list` with the name displayed in the app. If the connection fails, ensure Ollama is running. For a command-line installation, start `ollama serve` in a separate terminal with cloud features disabled. If the lab computer runs out of memory, try a smaller local model and one section at a time.

## A two-minute demonstration

1. Select **Try a sample PDF** and open **Read extracted text**. Locate the two page labels in the [binary search handout](examples/binary-search.pdf).
2. Generate **Simple notes**. Check that the sorted-list condition remains and that the model keeps the worst-case and best-case bounds separate.
3. Choose **Ask the PDF** and ask “Why can we discard 18 and all smaller values?” Compare the answer with page 1. Then ask “Who invented the algorithm?” The handout gives no name, so the model should say it lacks evidence.
4. Create **Flashcards** and select a question to reveal its answer. In **Practice**, type a solution before opening the worked answer.
5. Select **Save as text** to keep results from the current tool. A new generation replaces that tool's previous set. Q&A keeps a list of independent questions. Changing the PDF or refreshing clears the study session, including unsaved drafts.

## Explain the code step by step

| Step | Read | What to demonstrate |
| --- | --- | --- |
| 1 | [documents.py](documents.py) | `extract_pages` reads text in memory and retains blank page positions. |
| 2 | [documents.py](documents.py) | `passages` adds page labels. `sections` packs excerpts into at most 3,000 characters. For a long PDF, `relevant_text` ranks passages by distinct words shared with the question and selects three. |
| 3 | [model.py](model.py) | Python checks [installed models](https://docs.ollama.com/api/tags) and sends messages to [Ollama chat](https://docs.ollama.com/api/chat). Only this file knows the model address. |
| 4 | [study.py](study.py) | The instructions vary by task. Notes and answers use plain text. Flashcards and practice use a JSON schema and Python validates the question and answer pairs. |
| 5 | [app.py](app.py) and [static/app.js](static/app.js) | The browser sends the PDF once, stores sections in tab memory and requests one result per section. Q&A sends all sections to Python for retrieval. The browser renders generated text and handles downloads. |

For a longer PDF, choose one section for speed or process all sections sequentially. **Stop** finishes the current request first. Only Q&A uses keyword retrieval. Previous questions do not become model context.

## Test and evaluate

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The tests use real PDF extraction and simulated Ollama responses. They check the program's behavior. To measure learning material quality, run the [manual evaluation](EVALUATION.md) with an actual model.

**Limits** — 10 MB, 100 pages and 200,000 extracted characters per upload. Scans need OCR elsewhere. Tables, formulas, multi-column layouts and figures can lose information. Page numbers refer to PDF order. Exact word matching may miss paraphrases. Character counts only approximate model token use. A model can omit a condition, invent an answer or cite the wrong page. Verify its claims against the original, especially for long documents.

## Configuration and future hosting

Set environment variables in the Python server's terminal before starting the app.

| Setting | Default | Purpose |
| --- | --- | --- |
| `OLLAMA_MODEL` | `qwen2.5:3b` | Name of an installed local instruction model. Use one that supports structured responses. |
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434` | Ollama's root address, without `/api/chat`. |
| `ALLOW_REMOTE_OLLAMA` | unset | A non-loopback model server requires `1` and HTTPS. Only use an operator-controlled private service. |
| `PORT` | `8000` | Port for the loopback lab server. |

For example, after installing a second model, set `$env:OLLAMA_MODEL = "qwen2.5:1.5b"` in PowerShell and restart Python. The browser cannot set the server address. The app rejects explicit cloud tags. Disable cloud functionality in Ollama too, since a model alias can hide its origin.

**Keep the built-in server local.** It has no accounts or production isolation. GitHub distributes the source. A hosted version would process documents on the host and must explain that change to students before upload.

Before hosting, run `app:application` under a production WSGI server behind an HTTPS reverse proxy. Require authentication, restrict allowed hosts and origins, apply CSRF protection and enforce per-user quotas, timeouts and a bounded inference queue. Isolate the PDF parser with memory and CPU limits, keep dependencies patched and use [OWASP's upload checklist](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html). Keep Ollama on loopback or a private authenticated network with an allowlisted destination. Never expose its API publicly. Exclude document bodies and questions from logs and define retention and access rules. The lab app does not write uploaded files to disk. Review server, proxy and model logging separately.
