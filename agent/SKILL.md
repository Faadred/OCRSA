---
name: ocrsa
description: Read Arabic, bilingual (Arabic + English), and multilingual scanned PDFs, images, and tables locally with OCRSA via CLI or MCP. Export editable Word (.docx), Excel (.xlsx), searchable PDF, Markdown, HTML, JSON, or TXT with optional PII redaction (--redact), batch-process folders, retrieve cited passages, or connect custom Ollama/LM Studio/GGUF vision models.
---

# OCRSA — AI Agent Playbook

OCRSA (`https://github.com/Faadred/OCRSA`) runs **100% locally** on the user's PC (CUDA / Vulkan / CPU, zero cloud uploads, GNU AGPL-3.0-or-later). It ships with built-in presets (`fast` → **ATHR-OCR-v1**, `accurate` → **Nuqta 4B**, `ocrsa`/`charts` → **OCRSA · Charts** fine-tune), downloads from [`datasets/Faadred/OCRSA-Models`](https://huggingface.co/datasets/Faadred/OCRSA-Models) with automatic upstream fallback, and supports **Bring Your Own OCR Model** (Ollama, LM Studio, OpenAI-compatible vision API, or local `.gguf` + `mmproj`).

```bash
# Install directly from GitHub if not yet installed
pip install git+https://github.com/Faadred/OCRSA.git
ocrsa setup --preset fast --json
```

> **Rule #1 — You are already the LLM.**
> Never ask the user to download or configure a separate chat model just to answer questions about their documents. Extract text/tables directly with `read`/`tables` or pull cited passages with `retrieve`, and answer in your own turn.

> **Self-discovery shortcut:** At any time you can run `ocrsa --help`, `ocrsa <subcommand> --help`, or `ocrsa guide` (`--json` supported) for the live cheatsheet on the installed version.

---

## Decision Tree — What Does the User Want?

| User request | Exact command | What to send back to the user |
| --- | --- | --- |
| **Quick answer or summary in chat** (single doc or few pages) | `ocrsa read scan.pdf --pages 1-3 --fast --no-library --no-save --inline --json` | Answer directly from JSON `markdown` / `text`. No files written, library stays clean. |
| **Extract tables / financial report** | `ocrsa tables statement.pdf --json` *(or add `-o tables.xlsx`)* | Summarize structured `tables` (`columns` + `rows`) and, if saved, share the `.xlsx` / `.csv` / `.json` path. |
| **Editable Arabic Word doc or Searchable PDF** | `ocrsa export contract.pdf -f docx,pdf -o out --json` *(or `ocrsa read contract.pdf -f docx,pdf -o out --json`)* | Share the generated file path(s) from JSON `outputs`. |
| **Sensitive doc with personal data (IDs, phones, IBANs, cards, emails)** | Add `--redact` to `read`, `batch`, or `export` — e.g. `ocrsa read id.pdf -f docx,pdf --redact -o out --json` | Share the redacted file path(s) and report `masked` count. Library copy remains unmasked. |
| **Folder of many PDFs + Q&A with citations** | `ocrsa batch scans\ --glob "*.pdf" --fast -f md,json -o out --json` then `ocrsa retrieve "السؤال" -k 6 --json` | Batch uses one warm model; synthesize your answer from `passages` citing `[1]`, `[2]` + page numbers. |
| **Bootstrap OCRSA on a fresh PC** | `ocrsa setup --preset fast --json` *(preview with `--dry-run`)* | Report installed `llama-server` backend and starter model. Use `--preset none` for runtime only. |
| **Register the user's own OCR model** (Ollama / LM Studio / API / GGUF) | `ocrsa models add --name "My VL" --kind api --url http://localhost:11434/v1 --model qwen2.5vl:7b --json` | Use it via `--engine custom:my-vl`. Remove later via `ocrsa models remove custom:my-vl --json`. |

---

## Export Formats (`-f`, comma-separated)

| Format | Flag | Details |
| --- | --- | --- |
| **Markdown** | `md` | Headings, RTL/LTR text, Markdown tables (default for `read`). |
| **Plain text** | `txt` | Clean UTF-8 text. |
| **JSON** | `json` | Structured blocks, bounding boxes, and confidence scores. |
| **Word** | `docx` | Editable Word document with RTL Arabic paragraphs and tables. |
| **Excel** | `xlsx` | Real numeric values, RTL sheets, accounting parentheses `(17,432)` → `-17432`. |
| **HTML** | `html` | Standalone `dir="rtl"` HTML document. |
| **Searchable PDF** | `pdf` | Original page images + invisible shaped Arabic text layer. |

**PII redaction (`--redact`):** Supported on `read`, `batch`, and `export` (and `redact: true` on MCP `ocr_document` and `export_document`). Replaces Saudi national IDs, phones, IBANs, credit cards, and emails with `[ID]`, `[PHONE]`, `[IBAN]`, `[CARD]`, and `[EMAIL]` **in outputs only**.

---

## Path A — CLI (any shell-capable agent, zero MCP setup)

Every command supports `--json` and guarantees **strict UTF-8 JSON on stdout** (progress, logs, and warnings go strictly to stderr).

### 1. Bootstrap & inspect

```powershell
ocrsa setup --preset fast --dry-run --json   # preview runtime + starter model download
ocrsa setup --preset fast --json             # auto-fetch llama-server (~30 MB) + starter model
ocrsa doctor --json                          # hardware profile, backend, installed models
ocrsa models list --json                     # presets, real display names, custom models, fit
ocrsa guide --json                           # structured workflow cheatsheet
```

### 2. Single file, batch folder, tables, and redaction

```powershell
# Ephemeral read (fast, inline JSON, nothing saved to disk or library)
ocrsa read scan.pdf --pages 1-3 --fast --no-library --no-save --inline --json

# Export editable Word + Excel + Searchable PDF with PII masking
ocrsa read contract.pdf -f docx,xlsx,pdf --redact -o out --json

# Batch-OCR a folder using a single warm model instance
ocrsa batch scans\ --glob "*.pdf" --recursive --fast -f md,json -o out --json

# Structured table extraction (columns + rows JSON + optional .xlsx/.csv/.json)
ocrsa tables statement.pdf -o tables.xlsx --json
```

### 3. Library search, citations & re-export

```powershell
ocrsa list --json
ocrsa retrieve "ما مدة العقد؟" -k 6 --json                # expanded passages with [1], [2] citations
ocrsa search "غرامة التأخير" --json                       # compact hybrid BM25 + semantic hits
ocrsa show contract.pdf --pages 1-2 -f md --json
ocrsa export contract.pdf -f docx,pdf --redact -o out --json
```

### 4. Bring Your Own OCR Model (BYO-OCR)

```powershell
# External OpenAI-compatible vision API (Ollama, LM Studio, vLLM, remote API)
ocrsa models add --name "Ollama Qwen2.5-VL" --kind api `
    --url http://localhost:11434/v1 --model qwen2.5vl:7b --json

# Local GGUF vision model + projector
ocrsa models add --name "My Local VL" --kind gguf `
    --model-path C:\models\vl.gguf --mmproj C:\models\mmproj.gguf --json

# Run with the custom model / remove it later
ocrsa read scan.pdf --engine custom:ollama-qwen2-5-vl --json
ocrsa models remove custom:ollama-qwen2-5-vl --json
```

### 5. Daemon lifecycle & setup helper

```powershell
ocrsa status --json                    # running daemon & loaded warm models
ocrsa unload --json                    # unload warm daemon models to free RAM/VRAM
ocrsa agent-setup --target mcp --json  # ready-to-paste MCP JSON (uses python.exe, never pythonw.exe)
```

### Exit Codes

| Code | Meaning | Agent action |
| ---: | --- | --- |
| `0` | Success | Parse JSON from stdout. |
| `1` | Runtime error | Inspect `error` in stdout JSON and retry or report. |
| `2` | Invalid input / missing file / bad args | Fix the file path, format, page spec, or engine/doc ID. |
| `3` | Required model not installed | Run `ocrsa setup --preset fast --json` or `ocrsa models install <target> --json` and retry. |

---

## Path B — MCP Server (13 warm tools for Claude, Cursor, Hermes, Antigravity)

Generate the exact config for this PC (always uses `python.exe`, never `pythonw.exe`):

```powershell
ocrsa agent-setup --target mcp
```

Or run the stdio server directly:

```powershell
ocrsa mcp --idle-minutes 5
```

### Available MCP Tools (13)

- `ocr_document(path?, image_base64?, pages?, engine="auto", format="markdown", save_to_library=false, redact=false, fast=false)` — read a PDF or image (built-in, preset, or `custom:*` engine) and return Markdown/text + structured tables directly.
- `extract_tables(path?, doc_id?, pages?, engine="auto", out_path?)` — extract structured table JSON (`columns` + `rows`) and optionally save `.xlsx`, `.csv`, or `.json`.
- `search_documents(query, folder?, limit=10, use_meaning=true)` — Arabic-aware hybrid BM25 + semantic search over the local library.
- `retrieve_passages(query, folder?, k=6, use_meaning=true)` — expanded passages with `[1]`, `[2]` citations for answering directly.
- `list_documents(folder?)` — list documents and folders in the library.
- `get_document(doc_id, pages?, format="markdown")` — read an already-OCR'd document from the library.
- `export_document(doc_id, formats, out_dir, redact=false)` — export to `md`, `txt`, `json`, `docx`, `xlsx`, `html`, or searchable `pdf`.
- `list_models()` — presets (`fast`, `accurate`, `ocrsa`), all built-in + custom engines, real `display_name`s, install status, size MB, hardware fit, and active engine.
- `add_custom_model(name, kind, url?, model?, api_key?, model_path?, mmproj_path?, prompt?, description?)` — register a user-supplied Vision API (Ollama/LM Studio/API) or local GGUF + mmproj OCR model.
- `list_engines()` — list built-in and custom OCR engines with `display_name`, license, and recommended engine.
- `system_info()` — hardware profile, GPU/VRAM, backend, installed engines, and loaded warm models.
- `unload_models()` — immediately unload warm OCR/embedding models to free RAM/VRAM.
- `ask_documents(question, folder?, k?, llm_url?)` — *strictly optional*, only when the user explicitly configured their own chat LLM inside OCRSA.

### Optional Warm Daemon

Share one warm model across multiple agents, browser users, or MCP clients without cold-starting each time:

```powershell
ocrsa serve --port 8765 --idle-minutes 5
```

Set `OCRSA_DAEMON_URL=http://127.0.0.1:8765` to have `ocrsa mcp` forward calls to the running daemon.
