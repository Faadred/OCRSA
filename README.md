# OCRSA

**Local, open-source Arabic, bilingual & multilingual document OCR for normal laptops, workstations, and AI agents.**

Turn scanned PDFs, contracts, invoices, forms, and images into editable text, structured Excel tables, Word documents, Markdown, JSON, HTML, and searchable PDFs — **100% on your own machine**. No cloud uploads, no accounts, no subscriptions, licensed under **GNU AGPL-3.0-or-later**.

<div dir="rtl">

**حوّل المستندات الممسوحة وملفات PDF والصور العربية والإنجليزية إلى نص وجداول قابلة للتحرير — بالكامل على جهازك.** بدون رفع أي ملف للسحابة، وبدون حساب أو اشتراك. يعمل على الحواسيب المحمولة العادية ومحطات العمل (CUDA / Vulkan / CPU)، ويدعم إضافة نماذج قراءة مخصصة (Ollama / LM Studio / GGUF)، مع استوديو ويب محلي، وتطبيق سطح مكتب، وواجهة CLI وMCP مخصّصة لوكلاء الذكاء الاصطناعي.

</div>

> **Quick-install for AI Agents:** Copy and paste this into Claude Code, Cursor, Codex, Hermes, or Antigravity:
> ```text
> Install OCRSA from https://github.com/Faadred/OCRSA (pip install git+https://github.com/Faadred/OCRSA.git), run `ocrsa setup --preset fast --json`, read `ocrsa guide`, and use it to extract text/tables locally from my Arabic/English PDFs and images.
> ```

<p align="center">
  <img src="docs/screenshots/web-studio-dark.png" alt="OCRSA Local Web Studio — Arabic Umm al-Qura gazette fit-to-page" width="88%" />
</p>

<table>
  <tr>
    <td width="33%"><img src="docs/screenshots/web-library-dark.png" alt="Web Studio Library" /></td>
    <td width="33%"><img src="docs/screenshots/desktop-library-dark.png" alt="Desktop App Library" /></td>
    <td width="33%"><img src="docs/screenshots/web-settings-dark.png" alt="Settings — Real Model Names & BYO-OCR" /></td>
  </tr>
</table>

---

## Lightweight Distribution & One-Command Setup

OCRSA ships as a **tiny ~2 MB repository** on [GitHub (`Faadred/OCRSA`)](https://github.com/Faadred/OCRSA) with zero bundled weights or gigabyte binaries:

- **Runtime on demand:** `ocrsa setup` auto-fetches the matching `llama-server` binary (~30 MB Vulkan/CPU or CUDA) for your machine.
- **Central Models Hub:** Models download once from [`huggingface.co/datasets/Faadred/OCRSA-Models`](https://huggingface.co/datasets/Faadred/OCRSA-Models) (with automatic fallback to upstream Hugging Face repos) and cache locally under `data/models/` or `$OCRSA_HOME/models/`. Set `OCRSA_MODELS_REPO=off` to download only from upstream repos.
- **Zero wasted disk space:** Only download the models you actually use — or skip downloads entirely and plug in your own Ollama / LM Studio / OpenAI-compatible vision model or local `.gguf`!

```powershell
# Preview what will be installed (no downloads)
ocrsa setup --preset fast --dry-run --json

# One-command bootstrap: fetches llama-server + best starter model for this PC
ocrsa setup --preset fast --json
# Other presets: --preset accurate | --preset ocrsa | --preset none (runtime only)
# Optional backend override: --backend auto | cuda | vulkan | cpu
```

---

## Quickstart

### Option 1 — Windows App (No Python Required)

Download from [**GitHub Releases**](https://github.com/Faadred/OCRSA/releases):

- **Installer:** `OCRSA-0.2.1-Setup-win64-vulkan.exe` — standard Windows installer (adds Start Menu & optional Desktop shortcuts + optional `ocrsa-cli` on `PATH`; keeps your library & models on upgrade).
- **Portable:** `OCRSA-0.2.1-Portable-win64-vulkan.zip` — unzip and double-click **`OCRSA.exe`** (Desktop App) or **`OCRSA-Web.exe`** (Local Web Studio).

Inside the release folder, **`ocrsa-cli.exe`** also provides the full CLI and MCP server for AI agents.

### Option 2 — AI Agents & Developers (CLI / MCP / Python)

```powershell
pip install git+https://github.com/Faadred/OCRSA.git         # CLI, MCP, HTTP daemon & Web Studio
pip install "ocrsa[gui] @ git+https://github.com/Faadred/OCRSA.git"   # + PySide6 Desktop App
ocrsa setup --preset fast                                    # auto-fetch llama-server + starter model
ocrsa web                                                    # launch Local Web Studio in your browser
```

### Source Checkout (Windows)

```powershell
git clone https://github.com/Faadred/OCRSA.git
cd OCRSA
. .\env.ps1 -Setup            # one-time Python 3.12 + .venv dependencies
ocrsa setup --preset fast     # auto-fetch llama-server + starter OCR model
.\OCRSA-Web.bat               # launch Local Web Studio in your browser
.\OCRSA.bat                   # or launch the PySide6 Desktop App
```

---

## Capabilities Matrix

| Capability | Web Studio (`ocrsa web`) | Desktop App (`OCRSA.bat`) | Agent CLI (`ocrsa`) | MCP Server (`ocrsa mcp`) |
| --- | :---: | :---: | :---: | :---: |
| **Arabic RTL / English LTR UI** | ✅ Dark & Light | ✅ Dark & Light | UTF-8 JSON / Text | UTF-8 JSON-RPC |
| **Office LAN Sharing** | ✅ `--lan --port 8765` | — | via `ocrsa serve --lan` | via `OCRSA_DAEMON_URL` |
| **Read PDFs & Images** (`.pdf`, `.png`, `.jpg`, `.tif`, `.bmp`, `.webp`) | ✅ | ✅ | ✅ `read` / `batch` | ✅ `ocr_document` |
| **Export: Markdown (`.md`)** | ✅ | ✅ | ✅ `-f md` | ✅ `export_document` |
| **Export: Plain Text (`.txt`)** | ✅ | ✅ | ✅ `-f txt` | ✅ `export_document` |
| **Export: JSON (`.json`)** (blocks, boxes, confidence) | ✅ | ✅ | ✅ `-f json` | ✅ `export_document` |
| **Export: Word (`.docx`)** (editable RTL paragraphs & tables) | ✅ | ✅ | ✅ `-f docx` | ✅ `export_document` |
| **Export: Excel (`.xlsx`)** (real numbers, RTL sheets, `(1,234)` → `-1234`) | ✅ | ✅ | ✅ `-f xlsx` | ✅ `export_document` / `extract_tables` |
| **Export: HTML (`.html`)** (standalone RTL) | ✅ | ✅ | ✅ `-f html` | ✅ `export_document` |
| **Export: Searchable PDF (`.pdf`)** (original scan + shaped Arabic text layer) | ✅ | ✅ | ✅ `-f pdf` | ✅ `export_document` |
| **PII Redaction** (Saudi IDs, phones, IBANs, cards, emails → `[ID]`, `[PHONE]`, …) | ✅ Export dialog | ✅ Export dialog | ✅ `--redact` on `read`, `batch`, `export` | ✅ `redact: true` on `ocr_document`, `export_document` |
| **Inline Editing, Crop Re-Read, Rotate & Deskew** | ✅ | ✅ + Undo/Redo | — | — |
| **Folders & Watched Folders** | ✅ Folders | ✅ Folders + Watch | `--folder` scoping | `folder` scoping |
| **Arabic-Aware Hybrid Search** (BM25 + optional semantic vectors) | ✅ + `Ctrl+K` | ✅ | ✅ `search` / `retrieve` | ✅ `search_documents` / `retrieve_passages` |
| **Bring Your Own OCR Model** (Ollama / LM Studio / API / GGUF) | ✅ Settings modal | ✅ Settings dialog | ✅ `models add` / `remove` | ✅ `add_custom_model` |
| **Optional BYO Chat LLM** (*Ask your documents*) | ✅ Optional | ✅ Optional | ✅ `ask` (optional) | ✅ `ask_documents` (optional) |

> **Strictly Optional Bring-Your-Own Chat LLM:** OCRSA never bundles or auto-downloads a chat LLM. AI agents are already LLMs — they extract text/tables directly (`read`, `tables`) or pull cited passages (`retrieve`) and answer in their own turn. Standalone *Ask your documents* Q&A is purely optional and connects to your own OpenAI-compatible server (Ollama, LM Studio, or remote API) or a local chat `.gguf` file you choose.

---

## How AI Agents Use OCRSA

OCRSA is **self-documenting** — an agent only needs `ocrsa --help` or `ocrsa guide` to know every command, format, flag, and exit code without reading external docs.

### When to Return Inline Text vs Generate a File

- **Quick question or summary in chat:** Run ephemeral OCR with `--no-library --no-save --fast --inline --json` and answer directly from the returned JSON `markdown`/`text`.
- **Financial report or table extraction:** Run `ocrsa tables statement.pdf -o tables.xlsx --json`. Summarize the structured `tables` JSON in chat and send the generated `.xlsx` path back to the user.
- **Deliverable document (editable Arabic Word or Searchable PDF):** Run `ocrsa export contract.pdf -f docx,pdf -o out --json` (or `ocrsa read contract.pdf -f docx,pdf -o out --json`) and share the generated file paths from `outputs`.
- **Sensitive documents with personal data:** Add `--redact` to `read`, `batch`, or `export`. Redacted identifiers are replaced with `[ID]`, `[PHONE]`, `[IBAN]`, `[CARD]`, and `[EMAIL]` **in outputs only** — the stored library document stays intact.
- **Folder of many PDFs + cited Q&A:** Run `ocrsa batch scans\ --glob "*.pdf" --fast -f md,json -o out --json` (one warm model), then `ocrsa retrieve "السؤال" -k 6 --json` and synthesize the answer with `[1]`, `[2]` citations.

### Discovery & Integration

```powershell
ocrsa --help                        # full overview, 7 export formats, --redact, exit codes & examples
ocrsa guide                         # compact decision-tree cheatsheet (add --json for structured data)
ocrsa agent-setup --target mcp      # ready-to-paste MCP config (always uses python.exe, never pythonw.exe)
ocrsa agent-setup --target skill    # path to agent/SKILL.md playbook
```

Every CLI command guarantees **strict UTF-8 JSON on stdout** when `--json` is passed (progress, warnings, and logs go strictly to stderr), with consistent exit codes: `0` success, `1` runtime error, `2` invalid input / missing file, `3` required model not installed.

Full agent playbook: [`agent/SKILL.md`](agent/SKILL.md) · Sample MCP config: [`agent/mcp.json.example`](agent/mcp.json.example).

### Common CLI Commands

```powershell
ocrsa setup --preset fast --json                                  # runtime + starter model
ocrsa doctor --json                                               # hardware, backend, installed models
ocrsa models list --json                                          # presets, real names, custom models
ocrsa read scan.pdf --pages 1-3 --fast --no-library --no-save --inline --json
ocrsa read id_scan.pdf -f docx,pdf --redact -o out --json         # PII-masked deliverables
ocrsa batch scans\ --glob "*.pdf" --fast -f md,json -o out --json # one warm model for whole folder
ocrsa tables statement.pdf -o tables.xlsx --json                  # columns/rows JSON + Excel
ocrsa export contract.pdf -f docx,xlsx,pdf --redact -o out --json # re-export without re-reading
ocrsa list --json                                                 # library documents & folders
ocrsa retrieve "ما مدة العقد؟" -k 6 --json                        # expanded cited passages
ocrsa search "غرامة التأخير" --json                               # Arabic-aware hybrid search
ocrsa status --json                                               # daemon & loaded warm models
ocrsa unload --json                                               # free RAM/VRAM immediately
```

### Optional Warm Daemon & MCP Reuse

```powershell
ocrsa serve --port 8765 --idle-minutes 5   # headless API + Web UI (auto-unloads idle models)
ocrsa web --lan --port 8765                # share the Web Studio across your office LAN
```

Set `OCRSA_DAEMON_URL=http://127.0.0.1:8765` to have `ocrsa mcp` (13 tools) forward calls to the warm daemon instead of loading a second model instance.

---

## Models & Hardware Profiles

OCRSA detects your GPU, VRAM, RAM, and CPU automatically (`high`, `medium`, `lite`, `cpu`) and tunes `llama-server` layers, parallelism, and KV-cache quantization. Every model keeps its clear, unique real name — **`OCRSA`** is reserved exclusively for our fine-tuned chart-to-table specialist (`surya2_ocrsa`).

| Model Name | Engine ID | Preset | Hardware Fit | Size | License | Best For |
| --- | --- | --- | --- | ---: | --- | --- |
| **Nuqta 4B · Most accurate** | `nuqta4b` | `accurate` (`high`) | 10+ GB GPU | ~5.3 GB | Apache-2.0 | Maximum accuracy on complex reports, contracts & charts |
| **Nuqta 4B (Q4) · Balanced** | `nuqta4b_q4` | `accurate` (`cpu`/`lite`/`medium`) | 6–8 GB GPU / RAM | ~3.2 GB | Apache-2.0 | Contracts, tables & financial statements on mid-range PCs |
| **ATHR-OCR-v1 · Fast** | `athr08b` | `fast` (`lite`/`medium`/`high`) | 2–4 GB GPU | ~1.0 GB | CC BY-NC 4.0 | Fast bilingual Arabic + English scans, tables & handwriting |
| **ATHR-OCR-v1 (Q4) · Ultra-light** | `athr08b_q4` | `fast` (`cpu`) | CPU / normal laptop | ~652 MB | CC BY-NC 4.0 | Lightweight everyday OCR without a dedicated GPU |
| **OCRSA · Charts** | `surya2_ocrsa` | `ocrsa` *(alias: `charts`)* | 6+ GB GPU | ~1.4 GB (`Faadred/OCRSA-Models`) | Datalab OpenRAIL-M | Optional Surya 2 fine-tune for Saudi statistical charts (62% → 86% on chart tables) |
| **Nuqta 0.8B · Light** | `nuqta08b` | `fast` (commercial) | 4 GB GPU | ~1.0 GB | Apache-2.0 | Commercial-safe light engine for letters, memos & forms |
| **Nuqta 0.8B (Q4) · Ultra-light** | `nuqta08b_q4` | `fast` (commercial CPU) | CPU / laptop | ~765 MB | Apache-2.0 | Commercial-safe ultra-light engine for CPU laptops |
| **Surya 2 · Fast** | `surya2` | — | 6+ GB GPU | ~1.5 GB | Datalab OpenRAIL-M | Original Surya OCR 2 base model with exact block boxes |
| **dots.mocr · Tables helper** | `dots_mocr` | — | GPU | ~4.4 GB | MIT | Secondary table re-read helper |

Set `OCRSA_COMMERCIAL=1` to restrict presets and UI choices to **Apache-2.0** models (`Nuqta 4B`, `Nuqta 4B (Q4)`, `Nuqta 0.8B`, `Nuqta 0.8B (Q4)`).
All models mirror from [`https://huggingface.co/datasets/Faadred/OCRSA-Models`](https://huggingface.co/datasets/Faadred/OCRSA-Models) with automatic upstream fallback (`OCRSA_MODELS_REPO=off` to bypass the mirror; `OCRSA_MODEL_REPO=<repo-id>` to override `OCRSA · Charts`).

---

## Bring Your Own OCR Model (BYO-OCR)

Connect **any vision model** you already run — via an OpenAI-compatible multimodal API (**Ollama**, **LM Studio**, vLLM, cloud API) or a **local GGUF vision model + `mmproj`**. Custom models appear right alongside built-in engines in the Desktop App, Web Studio, CLI (`--engine custom:<slug>`), and MCP (`add_custom_model` / `list_models`).

### Via CLI

```powershell
# External Vision API (Ollama, LM Studio, or any OpenAI-compatible /v1 endpoint)
ocrsa models add --name "Ollama Qwen2.5-VL" --kind api `
    --url http://localhost:11434/v1 --model qwen2.5vl:7b --json

# Local GGUF vision model + projector
ocrsa models add --name "My Local VL" --kind gguf `
    --model-path C:\models\vl.gguf --mmproj C:\models\mmproj.gguf --json

# Use it like any built-in engine
ocrsa read scan.pdf --engine custom:ollama-qwen2-5-vl --json

# Remove when no longer needed
ocrsa models remove custom:ollama-qwen2-5-vl --json
```

### Via Desktop App, Web Studio, or MCP

- **Desktop App:** *Settings → Reading engine → `+ Add custom OCR model…`*
- **Web Studio:** *Settings → Reading engine → `+ Add custom OCR model`*
- **MCP:** Call `add_custom_model(name, kind, url?, model?, api_key?, model_path?, mmproj_path?, prompt?, description?)`

Custom models are stored locally in `data/custom_engines.json` (`$OCRSA_HOME/custom_engines.json`). API keys are never echoed in `models list` or `/v1/config` responses.

---

## Benchmarks (212 Public Arabic Pages)

| Model | deep.sa metric | Numbers found | Table F1 | Size | License |
| --- | ---: | ---: | ---: | ---: | --- |
| **Nuqta 4B (two-column re-read)** | **95.2%** | 94.3% | **54.1** | 5.3 GB | Apache-2.0 |
| **OCRSA** (`surya2_ocrsa`, fine-tuned Surya 2) | 94.6% | 93.7% | 47.0 | 1.5 GB | Datalab OpenRAIL-M |
| **Surya 2** (app pipeline) | 94.5% | 93.0% | 48.5 | 1.5 GB | Datalab OpenRAIL-M |
| **ATHR-OCR-v1 (Q8_0)** | **94.1%** | **94.5%** | **53.5** | **1.0 GB** | CC BY-NC 4.0 |
| **ATHR-OCR-v1 (Q4_K_M)** | **93.8%** | **93.6%** | **52.6** | **652 MB** | CC BY-NC 4.0 |
| **Nuqta 0.8B (Q8_0)** | 93.8% | 91.2% | 48.0 | 1.0 GB | Apache-2.0 |
| **dots.mocr** | 93.1% | 93.6% | 47.4 | 4.4 GB | MIT |
| *(alOCR 2.0, published cloud reference)* | *93.7%* | — | — | *cloud* | *Paid API* |

On the 3 hand-checked Saudi reference pages, **ATHR-OCR-v1** achieved **99.8% / 100% numbers / 92.9 table F1** on the Alinma financial statement (Q4_K_M: 99.7% / 100% / 88.1 vs Nuqta 4B: 99.2% / 98.8% / 78.0) and **99.7%** on the CMA circular; **Nuqta 4B** leads on chart-heavy pages (GASTAT: 94.1% vs ATHR-OCR-v1 69.6%).

---

## Development & Packaging

```powershell
# Tests, lint, and formatting
.venv\Scripts\python -m pytest -q
.venv\Scripts\python -m ruff check .
.venv\Scripts\python -m ruff format .

# Build a portable Windows release bundle
.venv\Scripts\python tools\build_release.py --backend vulkan --zip

# Upload local GGUF models to datasets/Faadred/OCRSA-Models (dry-run first)
.venv\Scripts\python tools\upload_hf_models.py --dry-run
```

Model training scripts live outside this product repository to keep the checkout tiny and focused.

---

## Licensing

- **OCRSA source code:** [GNU AGPL-3.0-or-later](LICENSE).
- **Runtime & libraries:** `llama.cpp` (MIT), PySide6 (LGPL), `pypdfium2` (Apache-2.0/BSD), `python-docx`, `openpyxl`, `BeautifulSoup` (MIT), `numpy` (BSD), `PyMuPDF` (AGPL-3.0).
- **OCR models:** Downloaded separately from their authors (or provided by you via BYO-OCR) and remain under their respective licenses — see `THIRD_PARTY_LICENSES.txt` (generated by `tools/make_licenses.py`).
