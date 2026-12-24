---
pretty_name: OCRSA Models Hub
license: other
language:
  - ar
  - en
tags:
  - ocr
  - arabic
  - gguf
  - llama-cpp
  - ocrsa
---

# OCRSA Models Hub (`Faadred/OCRSA-Models`)

Central GGUF model mirror for **[OCRSA](https://github.com/Faadred/OCRSA)** — local, open-source Arabic, bilingual & multilingual document OCR for laptops, workstations, and AI agents.

OCRSA automatically checks `datasets/Faadred/OCRSA-Models/models/<id>/` first and falls back to each model's upstream Hugging Face repo if a file is not mirrored here yet. Set `OCRSA_MODELS_REPO=off` to download exclusively from upstream repos.

## Directory Layout

| Folder | Model | Size | License | Upstream Source |
| --- | --- | ---: | --- | --- |
| `models/ocrsa/` | **OCRSA · Charts** (Surya OCR 2 LoRA fine-tuned for Saudi statistical charts & tables) | ~1.4 GB | Datalab OpenRAIL-M (non-commercial >$5M) | Fine-tuned by OCRSA from `datalab-to/surya-ocr-2-gguf` |
| `models/athr08b/` | **ATHR-OCR-v1 (Q8_0)** — Arabic + bilingual OCR, strong numbers & tables | ~1.0 GB | CC BY-NC 4.0 (non-commercial) | `saai-sa/ATHR-OCR-v1` / `mradermacher/ATHR-OCR-v1-GGUF` |
| `models/athr08b_q4/` | **ATHR-OCR-v1 (Q4_K_M)** — ultra-light laptop & CPU bilingual OCR | ~652 MB | CC BY-NC 4.0 (non-commercial) | `saai-sa/ATHR-OCR-v1` / `mradermacher/ATHR-OCR-v1-GGUF` |
| `models/nuqta4b/` | **Nuqta 4B (Q8_0)** — highest accuracy overall (95.2% on 212 public Arabic pages) | ~5.3 GB | Apache-2.0 | `SalahALHaismawi/Nuqta-Arabic-OCR-4B-GGUF` |
| `models/nuqta4b_q4/` | **Nuqta 4B (Q4_K_M)** — balanced for 6–8 GB GPUs | ~3.6 GB | Apache-2.0 | `SalahALHaismawi/Nuqta-Arabic-OCR-4B-GGUF` |
| `models/nuqta08b/` | **Nuqta 0.8B (Q8_0)** — light commercial-friendly OCR | ~1.0 GB | Apache-2.0 | `SalahALHaismawi/Nuqta-Arabic-OCR-0.8B-GGUF` |
| `models/nuqta08b_q4/` | **Nuqta 0.8B (Q4_K_M)** — ultra-light commercial-friendly OCR | ~765 MB | Apache-2.0 | `SalahALHaismawi/Nuqta-Arabic-OCR-0.8B-GGUF` |
| `models/surya2/` | **Surya OCR 2** — stock Datalab Surya 2 GGUF | ~1.4 GB | Datalab OpenRAIL-M (non-commercial >$5M) | `datalab-to/surya-ocr-2-gguf` |
| `models/dots_mocr/` | **dots.mocr** — optional table-page helper | ~4.2 GB | MIT | `rednote-hilab` |
| `models/embed/` | **Qwen3-Embedding-0.6B (Q8_0)** — optional semantic search model | ~639 MB | Apache-2.0 | `Qwen/Qwen3-Embedding-0.6B-GGUF` |

## About `models/ocrsa/` (Honest Benchmarks)

On our 212-page public Arabic benchmark (`misraj_dococr`, `kitab_pdf2md`, `kitab_hindawi`):

| Model | Combined Acc. | Numbers | Table F1 |
| --- | ---: | ---: | ---: |
| Nuqta 4B (Q8) | **95.2%** | 94.3% | **54.1** |
| OCRSA · Charts (Surya 2 fine-tune) | 94.6% | 93.7% | 47.0 |
| Surya OCR 2 (stock) | 94.5% | 93.0% | 48.5 |
| ATHR-OCR-v1 (Q8) | 94.1% | **94.5%** | 53.5 |
| ATHR-OCR-v1 (Q4) | 93.8% | 93.6% | 52.6 |

`OCRSA · Charts` is essentially tied with stock Surya 2 on general pages; its specific advantage is extracting printed values from **Saudi statistical charts (GASTAT-style) into Excel tables** (62% → 86% on our chart evaluation). For general documents, **Nuqta 4B** (highest accuracy) or **ATHR-OCR-v1** (best size/accuracy ratio for laptops) are recommended.

## Usage with OCRSA

```bash
pip install git+https://github.com/Faadred/OCRSA.git
ocrsa setup --preset fast        # downloads llama-server + ATHR-OCR-v1
ocrsa models install accurate    # downloads Nuqta 4B
ocrsa models install ocrsa       # downloads OCRSA · Charts from models/ocrsa/
```

## Licensing & Attribution

Each model retains its original upstream license listed in the table above. This mirror repository only hosts GGUF weights and does not relicense any third-party model. See [OCRSA `THIRD_PARTY_LICENSES.txt`](https://github.com/Faadred/OCRSA/blob/main/THIRD_PARTY_LICENSES.txt) for full license texts.
