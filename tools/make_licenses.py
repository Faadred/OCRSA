"""Write THIRD_PARTY_LICENSES.txt: the models, programs and Python packages OCRSA ships, with their licence texts.

    .venv\\Scripts\\python tools\\make_licenses.py            # all engines (the owner's build)
    .venv\\Scripts\\python tools\\make_licenses.py --commercial  # a build to sell: no Surya (see engines.commercial)

The app shows real model names alongside OCRSA's own fine-tuned model (`OCRSA · Charts`). Apache-2.0 and MIT require
their licence text and copyright notices to travel with the files, so this file goes in the install folder. Licence
texts of Python packages are copied from their installed dist-info, so they are exact. Rerun when packaging.
"""

from __future__ import annotations

import argparse
import re
import sys
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

MODELS = [
    # (what it does in OCRSA, model, author, licence, source, commercial use allowed)
    (
        "Reading (Nuqta 4B · Most accurate)",
        "Nuqta-Arabic-OCR 4B (GGUF)",
        "Salah Al-Haismawi; based on Qwen3.5 by the Qwen team, Alibaba Cloud",
        "Apache-2.0",
        "https://huggingface.co/SalahALHaismawi/Nuqta-Arabic-OCR-4B-GGUF",
        True,
    ),
    (
        "Reading (Nuqta 0.8B · Light)",
        "Nuqta-Arabic-OCR 0.8B (GGUF)",
        "Salah Al-Haismawi; based on Qwen3.5 by the Qwen team, Alibaba Cloud",
        "Apache-2.0",
        "https://huggingface.co/SalahALHaismawi/Nuqta-Arabic-OCR-0.8B-GGUF",
        True,
    ),
    (
        "Reading (ATHR-OCR-v1 · Fast / Ultra-light)",
        "ATHR-OCR-v1 (GGUF)",
        "saai-sa; quantized by mradermacher; based on OvisOCR3 / Qwen3.5",
        "CC BY-NC 4.0 (free for non-commercial, research and personal use)",
        "https://huggingface.co/saai-sa/ATHR-OCR-v1",
        False,
    ),
    (
        "Second reading of table pages (dots.mocr · Tables helper)",
        "dots.mocr (GGUF)",
        "rednote-hilab",
        "MIT",
        "https://huggingface.co/rednote-hilab",
        True,
    ),
    (
        "Search by meaning",
        "Qwen3-Embedding-0.6B (GGUF, Q8_0)",
        "Qwen team, Alibaba Cloud",
        "Apache-2.0",
        "https://huggingface.co/Qwen/Qwen3-Embedding-0.6B-GGUF",
        True,
    ),
    (
        "Reading (Surya 2 · Fast & OCRSA · Charts fine-tune)",
        "Surya OCR 2 (GGUF)",
        "Datalab",
        "Datalab OpenRAIL-M (free for personal use, research and organisations under $5M revenue/funding)",
        "https://huggingface.co/datalab-to/surya-ocr-2-gguf",
        False,
    ),
]
PROGRAMS = [
    (
        "llama.cpp (llama-server, the model runner, vendor/llama)",
        "The ggml authors",
        "MIT",
        "https://github.com/ggml-org/llama.cpp",
        "Copyright (c) 2023-2026 The ggml authors",
    ),
    (
        "Lucide Icons (bundled SVG icons, ocrsa/ui/icons and ocrsa/web/index.html)",
        "Lucide Contributors",
        "ISC",
        "https://lucide.dev / https://github.com/lucide-icons/lucide",
        "Copyright (c) for portions of Lucide are held by Cole Bemis 2013-2022 (Feather, MIT); all other portions Copyright (c) 2022 Lucide Contributors (ISC)",
    ),
    (
        "LLVM OpenMP runtime (vendor/llama)",
        "LLVM project",
        "Apache-2.0 with LLVM exception",
        "https://github.com/llvm/llvm-project",
        "see vendor/llama/LICENSE-LLVM-OpenMP",
    ),
    (
        "Page reading code for the Surya engine (ocrsa/engines/surya.py)",
        "Datalab (surya-ocr)",
        "Apache-2.0",
        "https://github.com/datalab-to/surya",
        "reimplemented from surya-ocr's Apache-2.0 code",
    ),
]
RUNTIME = ["pillow", "pypdfium2", "beautifulsoup4", "python-docx", "openpyxl", "rapidfuzz", "pyside6-essentials",
           "huggingface_hub", "pymupdf", "fonttools", "numpy"]  # fmt: skip
WARN = {"agpl": "AGPL: the whole app must be open source to ship this; replace it for a closed product",
        "lgpl": "LGPL: fine closed-source when linked as separate files (as here); keep it replaceable"}  # fmt: skip

MIT = """Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated
documentation files (the "Software"), to deal in the Software without restriction, including without limitation the
rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit
persons to whom the Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the
Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE
WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR
COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR
OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE."""


def _norm(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def packages(names: list[str]) -> list[metadata.Distribution]:
    """The runtime packages and everything they pull in (installed ones only)."""
    seen: dict[str, metadata.Distribution] = {}
    todo = list(names)
    while todo:
        n = _norm(todo.pop())
        if n in seen:
            continue
        try:
            d = metadata.distribution(n)
        except metadata.PackageNotFoundError:
            continue
        seen[n] = d
        for req in d.requires or []:
            if "extra ==" in req:
                continue
            todo.append(re.split(r"[ ;<>=!~\[(]", req, maxsplit=1)[0])
    return sorted(seen.values(), key=lambda d: _norm(d.metadata["Name"]))


def licence_name(d: metadata.Distribution) -> str:
    m = d.metadata
    lic = m.get("License-Expression") or ""
    if not lic:
        raw = (m.get("License") or "").strip()
        lic = raw if raw and len(raw) < 80 and "\n" not in raw else ""
    if not lic:
        classes = [
            c.split("::")[-1].strip() for c in m.get_all("Classifier") or [] if c.startswith("License ::")
        ]
        lic = ", ".join(classes)
    return lic or "see licence text"


def licence_texts(d: metadata.Distribution) -> list[tuple[str, str]]:
    out = []
    for f in d.files or []:
        name = f.name.upper()
        if any(k in name for k in ("LICENSE", "LICENCE", "COPYING", "NOTICE", "AUTHORS")) and f.suffix in (
            "",
            ".txt",
            ".md",
            ".rst",
        ):
            try:
                out.append(
                    (str(f), Path(d.locate_file(f)).read_text(encoding="utf-8", errors="replace").strip())
                )
            except OSError:
                pass
    return out


def apache_text() -> str:
    """Apache-2.0's full text, from an installed package that ships it (huggingface_hub does)."""
    for name in ("huggingface_hub", "pypdfium2", "rapidfuzz"):
        try:
            for _, text in licence_texts(metadata.distribution(name)):
                if "Apache License" in text and "TERMS AND CONDITIONS" in text:
                    return text
        except metadata.PackageNotFoundError:
            pass
    raise SystemExit("No Apache-2.0 licence text found among the installed packages")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument(
        "--commercial", action="store_true", help="a build to sell: leave out non-commercial models"
    )
    ap.add_argument("--out", default=str(ROOT / "THIRD_PARTY_LICENSES.txt"))
    args = ap.parse_args()

    rule = "=" * 100
    lines = [
        "OCRSA: third-party licences",
        "",
        "OCRSA includes the models, programs and libraries below. Each keeps its own licence, reproduced here as",
        "those licences require. OCRSA's own code and fine-tuned files are not covered by this file.",
        "",
        rule, "MODELS", rule, "",
    ]  # fmt: skip
    for use, model, author, lic, src, commercial in MODELS:
        if args.commercial and not commercial:
            continue
        lines += [
            f"{model}",
            f"  Used for: {use}",
            f"  By: {author}",
            f"  Licence: {lic}",
            f"  Source: {src}",
            "",
        ]
    lines += [rule, "PROGRAMS AND CODE", rule, ""]
    for what, author, lic, src, note in PROGRAMS:
        if args.commercial and "Surya" in what:
            continue
        lines += [what, f"  By: {author}", f"  Licence: {lic}", f"  Source: {src}", f"  {note}", ""]
    lines += ["llama.cpp licence (MIT):", "", "Copyright (c) 2023-2026 The ggml authors", "", MIT, ""]
    openmp = ROOT / "vendor" / "llama" / "LICENSE-LLVM-OpenMP"
    if openmp.exists():
        lines += [
            "LLVM OpenMP licence:",
            "",
            openmp.read_text(encoding="utf-8", errors="replace").strip(),
            "",
        ]
    lines += ["dots.mocr licence (MIT):", "", "Copyright (c) rednote-hilab", "", MIT, ""]

    lines += [rule, "PYTHON (the interpreter and its packages)", rule, ""]
    lines += [
        f"Python {sys.version.split()[0]}: Python Software Foundation License (https://docs.python.org/3/license.html)",
        "",
    ]
    warnings = []
    for d in packages(RUNTIME):
        name, ver, lic = d.metadata["Name"], d.version, licence_name(d)
        lines += [f"{name} {ver}: {lic}"]
        low = lic.lower().replace("affero gpl", "agpl").replace("affero general public", "agpl")
        for k, w in WARN.items():
            if k in low and not (k == "lgpl" and "agpl" in low):
                warnings.append(f"{name}: {w}")
        for fname, text in licence_texts(d):
            lines += ["", f"--- {name}: {fname}", "", text]
        lines += ["", "-" * 100, ""]

    lines += [
        rule,
        "APACHE LICENSE 2.0 (full text, for the Apache-2.0 items above)",
        rule,
        "",
        apache_text(),
        "",
    ]
    Path(args.out).write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {args.out} ({len(lines)} lines, {len(packages(RUNTIME))} packages)")
    for w in sorted(set(warnings)):
        print("  NOTE", w)


if __name__ == "__main__":
    main()
