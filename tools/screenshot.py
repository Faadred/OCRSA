"""Render the app off-screen with a document open and save a screenshot (for README and checks).

.venv\\Scripts\\python tools\\screenshot.py FILE OUT.png [--lang ar|en] [--page N] [--block N]
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("out")
    ap.add_argument("--lang", default="ar")
    ap.add_argument("--theme", choices=("dark", "light"), default="dark")
    ap.add_argument("--page", type=int, default=1)
    ap.add_argument("--block", type=int, default=-1)
    ap.add_argument("--size", default="1500x920")
    ap.add_argument("--search", help="show the library with these search results")
    ap.add_argument("--ask", help="ask this question (uses the Ask settings) and show the answer")
    ap.add_argument(
        "--llm-settings", action="store_true", help="save the language model settings dialog instead"
    )
    ap.add_argument("--settings", action="store_true", help="save the Settings dialog instead")
    args = ap.parse_args()
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

    from PySide6.QtWidgets import QApplication

    from ocrsa.ui import i18n, theme
    from ocrsa.ui.app import MainWindow

    app = QApplication(sys.argv)
    win = MainWindow()
    theme.apply_theme(app, args.theme)
    i18n.set_lang(args.lang)
    win._retranslate()
    w, h = (int(v) for v in args.size.split("x"))
    win.resize(w, h)
    win.show()
    if args.file == "library":
        win.show_library()
    elif (Path(args.file) / "document.json").exists():  # a document already in the library
        win.open_folder(args.file, args.page - 1, args.block)
    else:
        win.open_path(Path(args.file))
        while win.opener is not None:  # opening runs in the background
            app.processEvents()
        win.thumbs.setCurrentRow(args.page - 1)
    if args.search:
        win.show_library()
        win.library._show_section(1)
        win.library.search_box.setText(args.search)
        win.library.run_search()
    if args.ask:
        win.show_library()
        win.library._show_section(2)
        win.library.ask_box.setText(args.ask)
        win.library._ask_clicked()
        while win.asker is not None:  # answering runs in the background
            app.processEvents()
    if args.llm_settings or args.settings:
        from ocrsa.ui.llm_settings import LLMSettingsDialog
        from ocrsa.ui.settings import SettingsDialog

        dlg = SettingsDialog(win, win.cfg) if args.settings else LLMSettingsDialog(win, win.cfg)
        dlg.show()
        for _ in range(5):
            app.processEvents()
        dlg.grab().save(args.out)
        print(f"saved {args.out}")
        return
    if args.block >= 0:
        win._card_clicked(args.block)
    for _ in range(5):
        app.processEvents()
    if win.stack.currentIndex() == 1:
        win.view.fit_page(reset=True)
        app.processEvents()
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    win.grab().save(args.out)
    print(f"saved {args.out}")
    win.close()  # stops the model servers


if __name__ == "__main__":
    main()
