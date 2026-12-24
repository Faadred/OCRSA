"""OCRSA main window: library, search and Ask, open PDFs/images, read them on this PC, check and fix, export.

.venv\\Scripts\\pythonw -m ocrsa.ui.app [file]   (or OCRSA.bat)
"""

from __future__ import annotations

import copy
import dataclasses
import html as html_lib
import os
import sys
from pathlib import Path

from PySide6.QtCore import QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QAction, QGuiApplication, QIcon, QKeySequence, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSplitter,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .. import __version__
from ..ask import LocalLLM
from ..config import Config
from ..document import Block, Document
from ..engines import all_engines, get_engine
from ..export import FORMATS, TABLE_FORMATS, is_rtl, save_tables, to_text
from ..hardware import detect_hardware
from ..loader import SUPPORTED, thumbnail_path
from ..pipeline import Reader
from ..textnorm import normalize
from . import i18n, theme
from .blocks_panel import BlocksPanel
from .i18n import engine_title, t
from .library_view import LibraryView
from .llm_settings import LLMSettingsDialog
from .page_view import PageView
from .workers import (
    AskWorker,
    BatchExportWorker,
    DownloadWorker,
    ExportWorker,
    FileDownloadWorker,
    MeaningWorker,
    OpenWorker,
    QueueWorker,
    ReadPageWorker,
    ReadWorker,
    RegionWorker,
)


def find_in_document(doc: Document, query: str) -> list[tuple[int, int]]:
    """Return `(page_index, block_index)` pairs in reading order matching `query` (Arabic-loose)."""
    needle = normalize(query, "loose").lower()
    if not needle:
        return []
    hits: list[tuple[int, int]] = []
    for p_idx, page in enumerate(doc.pages):
        for b_idx, block in enumerate(page.blocks):
            if block.label == "picture":
                continue
            hay = normalize(block.text, "loose").lower()
            if needle in hay:
                hits.append((p_idx, b_idx))
    return hits


class ExportDialog(QDialog):
    MAIN = ("docx", "xlsx", "pdf")  # what most people want; the rest under "More formats"

    def __init__(self, parent, formats: list[str], folder: str, redact: bool = False):
        super().__init__(parent)
        self.setWindowTitle(t("export_title"))
        self.setMinimumWidth(520)
        self.folder = folder
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(t("export_pick")))
        self.boxes = {}

        def add(fmt: str, into) -> None:
            cb = QCheckBox(f"{t('fmt_' + fmt)}  (.{fmt})")
            cb.setToolTip(t(f"fmt_{fmt}_tip"))
            cb.setChecked(fmt in formats)
            self.boxes[fmt] = cb
            into.addWidget(cb)

        for fmt in self.MAIN:
            add(fmt, lay)
        self.more = QCheckBox(t("more_formats"))
        lay.addWidget(self.more)
        more_box = QWidget()
        more_lay = QVBoxLayout(more_box)
        more_lay.setContentsMargins(24, 0, 0, 0)
        for fmt in FORMATS:
            if fmt not in self.MAIN:
                add(fmt, more_lay)
        lay.addWidget(more_box)
        extra_chosen = any(f in formats for f in FORMATS if f not in self.MAIN)
        self.more.setChecked(extra_chosen)
        more_box.setVisible(extra_chosen)
        self.more.toggled.connect(lambda on: (more_box.setVisible(on), self.adjustSize()))
        lay.addSpacing(6)
        self.redact = QCheckBox(t("redact"))
        self.redact.setToolTip(t("redact_tip"))
        self.redact.setChecked(redact)
        lay.addWidget(self.redact)
        row = QHBoxLayout()
        self.folder_label = QLabel(folder, objectName="muted", wordWrap=True)
        pick = QPushButton(t("choose_folder"), clicked=self._pick)
        row.addWidget(QLabel(t("save_in")))
        row.addWidget(self.folder_label, 1)
        row.addWidget(pick)
        lay.addLayout(row)
        buttons = QDialogButtonBox()
        buttons.addButton(t("save"), QDialogButtonBox.ButtonRole.AcceptRole).setObjectName("primary")
        buttons.addButton(t("cancel"), QDialogButtonBox.ButtonRole.RejectRole)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)

    def _pick(self) -> None:
        d = QFileDialog.getExistingDirectory(self, t("choose_folder"), self.folder)
        if d:
            self.folder = d
            self.folder_label.setText(d)

    def chosen(self) -> list[str]:
        return [
            f for f, cb in self.boxes.items() if cb.isChecked() and (f in self.MAIN or self.more.isChecked())
        ]


def _path_key(p: Path) -> str:
    try:
        return str(p.resolve()).lower()
    except OSError:
        return str(p).lower()


def _finished(worker) -> None:
    """Release a worker whose finished/failed signal just arrived. The signal comes while run() is still
    returning; dropping the last reference before the thread has ended makes Qt abort the whole app."""
    if worker is not None:
        worker.wait(10000)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.cfg = Config.load()
        i18n.set_lang(self.cfg.ui_lang)
        theme.set_theme(self.cfg.ui_theme)
        theme.apply_palette()
        self.doc: Document | None = None
        self.page_index = 0
        self.readers: dict[str, Reader] = {}
        self.worker: ReadWorker | QueueWorker | None = None
        self.page_worker: ReadPageWorker | None = None
        self.region_worker: RegionWorker | None = None
        self.batch_exporter: BatchExportWorker | None = None
        self.opener: OpenWorker | None = None
        self.open_queue: list[Path] = []
        self.downloader: DownloadWorker | FileDownloadWorker | None = None
        self.asker: AskWorker | None = None
        self.exporter: ExportWorker | None = None
        self.llm: LocalLLM | None = None  # built-in language model for Ask, kept loaded between questions
        self.embedder = None  # meaning-search model (small), started on first use, kept running
        self.meaner: MeaningWorker | None = None
        self.meaning_dl: FileDownloadWorker | None = None
        self.save_timer = QTimer(self, singleShot=True, interval=1000, timeout=self._save_doc)
        self._undo: dict[tuple[str, int], list[list[Block]]] = {}
        self._redo: dict[tuple[str, int], list[list[Block]]] = {}
        self._find_matches: list[tuple[int, int]] = []
        self._find_pos = -1
        self._editing_snapshot_saved = False
        # Library folders: where each file being opened goes (path -> folder name), and the documents a watched
        # folder added that still have to be read.
        self.open_targets: dict[str, str] = {}
        self.watched_paths: set[str] = set()
        self.watch_to_read: list[str] = []
        self.watch_timer = QTimer(self, interval=30_000, timeout=self._check_watched)
        self.watch_timer.start()
        QTimer.singleShot(5_000, self._check_watched)
        self.setAcceptDrops(True)
        self.resize(1500, 920)
        self._build()
        self._retranslate()

    # ------------------------------------------------------------------ layout
    def _build(self) -> None:
        root = QWidget(objectName="root")
        outer = QVBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # Single calm icon-driven top bar (hidden on Home unless a background job runs)
        bar = QWidget(objectName="topbar")
        self.topbar = bar
        bl = QHBoxLayout(bar)
        bl.setContentsMargins(14, 8, 14, 8)
        bl.setSpacing(8)

        self.btn_home = QPushButton(objectName="icon_btn", clicked=self.show_library)
        self.btn_home.setIconSize(QSize(20, 20))
        self.btn_home.setFixedSize(36, 36)
        self.btn_home.setCursor(Qt.CursorShape.PointingHandCursor)
        self.doc_title_label = QLabel()
        self.doc_title_label.setStyleSheet("font-weight: 600; font-size: 10.5pt;")
        self.doc_title_label.setMaximumWidth(270)
        self.warn_badge = QLabel(objectName="warn_badge")
        self.warn_badge.hide()

        self.page_group = QFrame(objectName="pill_group")
        pgl = QHBoxLayout(self.page_group)
        pgl.setContentsMargins(4, 2, 4, 2)
        pgl.setSpacing(2)
        self.btn_prev = QPushButton(objectName="icon_btn", clicked=lambda: self.go_page(self.page_index - 1))
        self.btn_prev.setIconSize(QSize(18, 18))
        self.btn_prev.setFixedSize(30, 30)
        self.btn_prev.setCursor(Qt.CursorShape.PointingHandCursor)
        self.page_label = QLabel(objectName="muted")
        self.page_label.setStyleSheet("padding: 0 8px; font-weight: 600;")
        self.btn_next = QPushButton(objectName="icon_btn", clicked=lambda: self.go_page(self.page_index + 1))
        self.btn_next.setIconSize(QSize(18, 18))
        self.btn_next.setFixedSize(30, 30)
        self.btn_next.setCursor(Qt.CursorShape.PointingHandCursor)
        pgl.addWidget(self.btn_prev)
        pgl.addWidget(self.page_label)
        pgl.addWidget(self.btn_next)

        self.zoom_group = QFrame(objectName="pill_group")
        self.zoom_group.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        zgl = QHBoxLayout(self.zoom_group)
        zgl.setContentsMargins(4, 2, 4, 2)
        zgl.setSpacing(2)
        self.btn_zoom_out = QPushButton(objectName="icon_btn", clicked=lambda: self.view.zoom(1 / 1.2))
        self.zoom_label = QPushButton("100%", objectName="zoom_readout")
        self.zoom_label.setCursor(Qt.CursorShape.PointingHandCursor)
        self.zoom_label.clicked.connect(lambda: self.view.fit_page(reset=True))
        self.btn_zoom_in = QPushButton(objectName="icon_btn", clicked=lambda: self.view.zoom(1.2))
        self.btn_fit = QPushButton(objectName="icon_btn", clicked=lambda: self.view.fit_page(reset=True))
        for b in (self.btn_zoom_out, self.btn_zoom_in, self.btn_fit):
            b.setIconSize(QSize(18, 18))
            b.setFixedSize(30, 30)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
        zgl.addWidget(self.btn_zoom_out)
        zgl.addWidget(self.zoom_label)
        zgl.addWidget(self.btn_zoom_in)
        zgl.addWidget(self.btn_fit)

        self.btn_boxes = QPushButton(objectName="icon_btn", checkable=True, checked=True)
        self.btn_boxes.setIconSize(QSize(18, 18))
        self.btn_boxes.setFixedSize(34, 34)
        self.btn_boxes.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_boxes.toggled.connect(self._toggle_boxes)

        self.btn_find = QPushButton(objectName="icon_btn", clicked=self._toggle_find_bar)
        self.btn_find.setIconSize(QSize(18, 18))
        self.btn_find.setFixedSize(34, 34)
        self.btn_find.setCursor(Qt.CursorShape.PointingHandCursor)

        self.progress = QProgressBar(maximumWidth=200, textVisible=False)
        self.progress.hide()
        self.status_label = QLabel(objectName="muted")

        self.btn_tools = QPushButton(objectName="tool")
        self.btn_tools.setIconSize(QSize(18, 18))
        self.btn_tools.setFixedHeight(36)
        self.btn_tools.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_tools.setMenu(QMenu(self.btn_tools))
        self.act_area = QAction(self, checkable=True)
        self.act_area.toggled.connect(self._toggle_area_mode)

        self.btn_export = QPushButton(clicked=self.export_dialog)
        self.btn_export.setIconSize(QSize(18, 18))
        self.btn_export.setFixedHeight(36)
        self.btn_export.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_read = QPushButton(objectName="primary", clicked=self.read_or_stop)
        self.btn_read.setIconSize(QSize(18, 18))
        self.btn_read.setFixedHeight(36)
        self.btn_read.setCursor(Qt.CursorShape.PointingHandCursor)

        for w in (
            self.btn_home,
            self.doc_title_label,
            self.warn_badge,
            self.page_group,
            self.zoom_group,
            self.btn_boxes,
            self.btn_find,
            self.progress,
        ):
            bl.addWidget(w)
        bl.addWidget(self.status_label, 1)
        for w in (self.btn_tools, self.btn_export, self.btn_read):
            bl.addWidget(w)
        outer.addWidget(bar)

        self.stack = QStackedWidget()
        self.library = LibraryView()
        self.library.open_doc.connect(self.open_folder)
        self.library.open_hit.connect(self.open_hit)
        self.library.open_files.connect(self.open_dialog)
        self.library.read_all.connect(self.read_all)
        self.library.batch_export_requested.connect(self.batch_export_dialog)
        self.library.ask_requested.connect(self.ask)
        self.library.ask_stop.connect(self.stop_ask)
        self.library.llm_settings.connect(self.llm_settings_dialog)
        self.library.remove_doc.connect(self.remove_doc)
        self.library.index_built.connect(self._index_built)
        self.library.get_meaning.connect(self.download_meaning)
        self.library.settings_requested.connect(self.settings_dialog)
        self.library.theme_toggled.connect(self.toggle_theme)
        self.library.lang_toggled.connect(self.toggle_lang)
        self.stack.addWidget(self.library)

        doc_page = QWidget()
        dl = QVBoxLayout(doc_page)
        dl.setContentsMargins(6, 6, 6, 6)
        dl.setSpacing(6)

        # Inline in-document Find bar (Ctrl+F while viewing a document)
        self.find_bar = QWidget(objectName="findbar")
        fl = QHBoxLayout(self.find_bar)
        fl.setContentsMargins(8, 4, 8, 4)
        self.find_box = QLineEdit(clearButtonEnabled=True)
        self.find_box.textChanged.connect(self._run_doc_find)
        self.find_box.returnPressed.connect(lambda: self._step_find(1))
        self.find_label = QLabel(objectName="muted")
        btn_find_prev = QPushButton("‹", objectName="icon_btn", clicked=lambda: self._step_find(-1))
        btn_find_next = QPushButton("›", objectName="icon_btn", clicked=lambda: self._step_find(1))
        btn_find_close = QPushButton("×", objectName="icon_btn", clicked=self._close_find_bar)
        fl.addWidget(self.find_box, 1)
        fl.addWidget(self.find_label)
        fl.addWidget(btn_find_prev)
        fl.addWidget(btn_find_next)
        fl.addWidget(btn_find_close)
        self.find_bar.hide()
        dl.addWidget(self.find_bar)

        # Slim banner shown only while "Read area" crop mode is active
        self.crop_bar = QWidget(objectName="cropbar")
        cl = QHBoxLayout(self.crop_bar)
        cl.setContentsMargins(12, 5, 10, 5)
        self.crop_label = QLabel()
        self.btn_crop_cancel = QPushButton(objectName="tool", clicked=lambda: self.act_area.setChecked(False))
        cl.addWidget(self.crop_label, 1)
        cl.addWidget(self.btn_crop_cancel)
        self.crop_bar.hide()
        dl.addWidget(self.crop_bar)

        split = QSplitter(Qt.Orientation.Horizontal)
        self.thumbs = QListWidget(objectName="thumbs_strip")
        self.thumbs.setViewMode(QListWidget.ViewMode.IconMode)
        self.thumbs.setFlow(QListWidget.Flow.TopToBottom)
        self.thumbs.setWrapping(False)
        self.thumbs.setIconSize(QSize(110, 150))
        self.thumbs.setMovement(QListWidget.Movement.Static)
        self.thumbs.setFixedWidth(154)
        self.thumbs.setSpacing(4)
        self.thumbs.currentRowChanged.connect(self.show_page)
        self.view = PageView()
        self.view.zoom_changed.connect(self._on_zoom_changed)
        self.panel = BlocksPanel()
        self.view.block_clicked.connect(self.panel.select)
        self.view.region_selected.connect(self._on_region_selected)
        self.panel.block_clicked.connect(self._card_clicked)
        self.panel.block_changed.connect(self._on_block_edited)
        self.panel.block_relabeled.connect(self._on_block_relabeled)
        self.panel.block_deleted.connect(self._on_block_deleted)
        self.panel.block_merged.connect(self._on_block_merged)
        self.panel.block_added.connect(self._on_block_added)
        self.panel.save_table.connect(self.save_table)
        self.panel.cell_clicked.connect(lambda b, g, r, c: self.focus_cell(b, g, r, c))
        self.view.block_clicked.connect(lambda _: self.view.clear_focus())
        split.addWidget(self.thumbs)
        split.addWidget(self.view)
        split.addWidget(self.panel)
        split.setStretchFactor(1, 3)
        split.setStretchFactor(2, 2)
        split.setSizes([150, 760, 560])
        dl.addWidget(split, 1)
        self.stack.addWidget(doc_page)
        outer.addWidget(self.stack, 1)
        self.setCentralWidget(root)

        shortcuts = (
            (QKeySequence.StandardKey.Open, self.open_dialog),
            (QKeySequence.StandardKey.Save, self.export_dialog),
            (QKeySequence(Qt.Key.Key_PageDown), lambda: self.go_page(self.page_index + 1)),
            (QKeySequence(Qt.Key.Key_PageUp), lambda: self.go_page(self.page_index - 1)),
            (QKeySequence.StandardKey.Find, self._focus_search),
            (QKeySequence.StandardKey.Undo, self.undo_edit),
            (QKeySequence.StandardKey.Redo, self.redo_edit),
            (QKeySequence(Qt.Key.Key_Escape), self._on_escape),
        )
        for seq, fn in shortcuts:
            self.addAction(QAction(self, shortcut=seq, triggered=fn))

    def _on_zoom_changed(self, pct: int) -> None:
        self.zoom_label.setText(f"{pct}%")

    def _toggle_boxes(self, visible: bool) -> None:
        self.view.set_boxes_visible(visible)
        self._update_icons()
        self.btn_boxes.setToolTip(t("toggle_boxes_hide") if visible else t("toggle_boxes_show"))

    def _update_icons(self) -> None:
        rtl = i18n.LANG == "ar"
        reading = bool(self.worker and self.worker.isRunning())
        boxes_on = self.btn_boxes.isChecked()
        self.btn_home.setIcon(theme.icon("arrow-right" if rtl else "arrow-left", theme.TEXT, 20))
        self.btn_prev.setIcon(theme.icon("chevron-right" if rtl else "chevron-left", theme.TEXT, 18))
        self.btn_next.setIcon(theme.icon("chevron-left" if rtl else "chevron-right", theme.TEXT, 18))
        self.btn_zoom_out.setIcon(theme.icon("zoom-out", theme.TEXT, 18))
        self.btn_fit.setIcon(theme.icon("fit", theme.TEXT, 18))
        self.btn_zoom_in.setIcon(theme.icon("zoom-in", theme.TEXT, 18))
        self.btn_boxes.setIcon(
            theme.icon("eye" if boxes_on else "eye-off", theme.ACCENT if boxes_on else theme.MUTED, 18)
        )
        self.btn_find.setIcon(theme.icon("search", theme.TEXT, 18))
        self.btn_tools.setIcon(theme.icon("more", theme.TEXT, 18))
        self.btn_export.setIcon(theme.icon("download", theme.TEXT, 18))
        self.btn_read.setIcon(theme.icon("stop" if reading else "play", theme.ACCENT_INK, 18))

    def _retranslate(self) -> None:
        rtl = i18n.LANG == "ar"
        QGuiApplication.setLayoutDirection(
            Qt.LayoutDirection.RightToLeft if rtl else Qt.LayoutDirection.LeftToRight
        )
        self.setWindowTitle(f"{t('app_title')}  {__version__}")
        self.btn_home.setToolTip(t("back_to_library"))
        self.btn_export.setText(" " + t("export"))
        self.btn_tools.setText(" " + t("more_tools"))
        self.btn_tools.setToolTip(t("more_tools_tip"))
        self.btn_find.setToolTip(t("find_tip"))
        self.zoom_label.setToolTip(t("zoom_reset_tip"))
        self.btn_boxes.setToolTip(
            t("toggle_boxes_hide") if self.btn_boxes.isChecked() else t("toggle_boxes_show")
        )
        self.warn_badge.setToolTip(t("legend"))
        self.find_box.setPlaceholderText(t("find_in_doc"))
        self.crop_label.setText(t("crop_banner"))
        self.btn_crop_cancel.setText(t("cancel"))
        self._rebuild_tools_menu()
        for btn, key in (
            (self.btn_prev, "prev_page"),
            (self.btn_next, "next_page"),
            (self.btn_zoom_in, "zoom_in"),
            (self.btn_zoom_out, "zoom_out"),
            (self.btn_fit, "fit_page"),
        ):
            btn.setToolTip(t(key))
        self.btn_prev.setText("")
        self.btn_next.setText("")
        self.library.retranslate()
        self._update_model_label()
        self._update_buttons()
        self._update_icons()
        self._refresh_thumb_labels()
        if self.doc:
            self.show_page(self.page_index)

    def _rebuild_tools_menu(self) -> None:
        menu = self.btn_tools.menu()
        if menu is None:
            return
        menu.clear()
        menu.addAction(
            theme.icon("rotate-ccw", theme.TEXT, 16),
            t("rotate_left_tip"),
            lambda: self.rotate_current_page(False),
        )
        menu.addAction(
            theme.icon("rotate-cw", theme.TEXT, 16),
            t("rotate_right_tip"),
            lambda: self.rotate_current_page(True),
        )
        menu.addAction(
            theme.icon("deskew", theme.TEXT, 16),
            t("deskew_btn"),
            self.deskew_current_page,
        )
        menu.addSeparator()
        self.act_area.setIcon(theme.icon("crop", theme.TEXT, 16))
        self.act_area.setText(t("read_area"))
        menu.addAction(self.act_area)
        menu.addAction(
            theme.icon("refresh", theme.TEXT, 16),
            t("reread_page"),
            lambda: self.reread_current_page(None),
        )
        installed = [eid for eid, eng in all_engines().items() if eng.installed]
        if installed:
            sub = menu.addMenu(t("reread_page_with", name="…"))
            for eid in installed:
                sub.addAction(
                    engine_title(eid),
                    lambda _=False, e=eid: self.reread_current_page(e),
                )
        menu.addAction(
            theme.icon("fit", theme.TEXT, 16),
            t("fit_width"),
            lambda: self.view.fit_width(reset=True),
        )
        menu.addSeparator()
        menu.addAction(theme.icon("copy", theme.TEXT, 16), t("copy_page"), self.copy_page)
        menu.addAction(theme.icon("copy", theme.TEXT, 16), t("copy_all"), self.copy_all)
        menu.addAction(theme.icon("ask", theme.TEXT, 16), t("ask_this_doc"), self.ask_about_current_doc)
        menu.addSeparator()
        menu.addAction(theme.icon("plus", theme.TEXT, 16), t("open_files"), self.open_dialog)
        menu.addAction(theme.icon("settings", theme.TEXT, 16), t("settings"), self.settings_dialog)
        t_icon = "sun" if theme.current_theme() == "dark" else "moon"
        t_label = t("theme_light") if theme.current_theme() == "dark" else t("theme_dark")
        menu.addAction(theme.icon(t_icon, theme.TEXT, 16), t_label, self.toggle_theme)
        menu.addAction(theme.icon("globe", theme.TEXT, 16), t("lang_toggle"), self.toggle_lang)

    def _toggle_find_bar(self) -> None:
        if self.find_bar.isVisible():
            self._close_find_bar()
        else:
            self.find_bar.show()
            self.find_box.setFocus()
            self.find_box.selectAll()

    def _busy(self) -> bool:
        return bool(
            (self.worker and self.worker.isRunning())
            or (self.page_worker and self.page_worker.isRunning())
            or (self.region_worker and self.region_worker.isRunning())
            or (self.opener and self.opener.isRunning())
            or (self.batch_exporter and self.batch_exporter.isRunning())
        )

    def _update_buttons(self) -> None:
        busy = self._busy()
        reading = bool(self.worker and self.worker.isRunning())
        asking = bool(self.asker and self.asker.isRunning())
        on_doc = self.stack.currentIndex() == 1 and self.doc is not None
        self.topbar.setVisible(on_doc or reading or busy)
        self.btn_read.setText(
            " " + (t("stop") if reading else (t("read_again") if self.doc and self.doc.done else t("read")))
        )
        self.btn_read.setEnabled(reading or (on_doc and not busy and not asking))
        has_text = on_doc and any(p.status == "done" for p in self.doc.pages)
        self.btn_export.setEnabled(has_text and not busy)
        self.btn_home.setVisible(on_doc)
        self.doc_title_label.setVisible(on_doc)
        self.page_group.setVisible(on_doc)
        self.zoom_group.setVisible(on_doc)
        self.btn_boxes.setVisible(on_doc)
        self.btn_find.setVisible(on_doc)
        self.btn_tools.setVisible(on_doc)
        self.btn_tools.setEnabled(on_doc and not busy and not asking)
        self.act_area.setEnabled(on_doc and not busy and not asking)
        self.btn_read.setVisible(on_doc or reading)
        self.btn_export.setVisible(on_doc)
        if not on_doc:
            self.warn_badge.hide()
        self._update_icons()

    # ------------------------------------------------------------------ library
    def show_library(self) -> None:
        if self.doc:
            self.doc.save()
        if self.act_area.isChecked():
            self.act_area.setChecked(False)
        if not self._busy():
            self.status_label.setText("")
        self.library.refresh()
        self.stack.setCurrentIndex(0)
        self._update_buttons()
        # Build the search index now, so meaning search is usually ready before the first question.
        QTimer.singleShot(300, lambda: self.library.index() if self.stack.currentIndex() == 0 else None)

    def _focus_search(self) -> None:
        if self.stack.currentIndex() == 1 and self.doc is not None:
            self.find_bar.show()
            self.find_box.setFocus()
            self.find_box.selectAll()
            return
        self.show_library()
        self.library._show_section(1)
        self.library.search_box.selectAll()

    def _on_escape(self) -> None:
        if self.act_area.isChecked():
            self.act_area.setChecked(False)
        elif self.find_bar.isVisible():
            self._close_find_bar()

    def _close_find_bar(self) -> None:
        self.find_bar.hide()
        self._find_matches = []
        self._find_pos = -1
        self.find_label.setText("")

    def _run_doc_find(self, text: str) -> None:
        if not self.doc:
            return
        self._find_matches = find_in_document(self.doc, text)
        self._find_pos = -1
        if not self._find_matches:
            self.find_label.setText(t("find_none") if text.strip() else "")
            return
        self._step_find(1)

    def _step_find(self, delta: int) -> None:
        if not self._find_matches or not self.doc:
            return
        self._find_pos = (self._find_pos + delta) % len(self._find_matches)
        p_idx, b_idx = self._find_matches[self._find_pos]
        self.find_label.setText(t("find_count", n=self._find_pos + 1, total=len(self._find_matches)))
        if p_idx != self.page_index:
            self.thumbs.setCurrentRow(p_idx)
        self._card_clicked(b_idx)
        QTimer.singleShot(0, lambda b=b_idx: self.focus_block(b))

    def ask_about_current_doc(self) -> None:
        if not self.doc:
            return
        folder = self.doc.folder
        self.show_library()
        self.library.focus_doc_for_ask(folder)

    def open_folder(self, folder: str, page: int = 0, block: int = -1) -> None:
        try:
            doc = Document.load(Path(folder))
        except (OSError, ValueError, KeyError, TypeError) as e:
            QMessageBox.warning(self, t("error"), str(e))
            return
        self._show_doc(doc, page, block)

    def remove_doc(self, folder: str) -> None:
        """Delete OCRSA's copy of a document (page images, text, edits). The original file is not touched."""
        import shutil

        from ..loader import library_dir

        target = Path(folder).resolve()
        if library_dir().resolve() not in target.parents or self._busy():
            return
        name = next((d.name for d in self.library.docs if d.folder == folder), target.name)
        if (
            QMessageBox.question(self, t("doc_remove"), t("doc_remove_q", name=name))
            != QMessageBox.StandardButton.Yes
        ):
            return
        if self.doc and Path(self.doc.folder).resolve() == target:
            self.doc = None
        shutil.rmtree(target, ignore_errors=True)
        from ..folders import Folders

        f = Folders.load()
        f.forget(folder)
        f.save()
        self.library.refresh()
        self.status_label.setText(t("doc_removed", name=name))

    def open_hit(self, hit) -> None:
        self.open_folder(hit.doc_folder, hit.page, hit.block)
        if self.doc and Path(self.doc.folder) == Path(hit.doc_folder):
            QTimer.singleShot(0, lambda: self.focus_cell(hit.block, 0, hit.row, None) if hit.row >= 0
                              else self.focus_block(hit.block))  # fmt: skip

    def _page_image_scale(self, page):
        from PIL import Image

        path = self.doc.page_image(page)
        with Image.open(path) as im:
            return path, (im.width / page.width if page.width else 1.0), im.size

    def focus_block(self, block_index: int) -> None:
        """Pulse a whole block (a search hit or citation in running text)."""
        if not self.doc:
            return
        page = self.doc.pages[self.page_index]
        if not (0 <= block_index < len(page.blocks)):
            return
        _, sx, _ = self._page_image_scale(page)
        x0, y0, x1, y1 = (v * sx for v in page.blocks[block_index].bbox)
        self.view.focus(QRectF(x0, y0, x1 - x0, y1 - y0))

    def focus_cell(self, block_index: int, table: int, row: int, col: int | None) -> None:
        """Highlight one table cell on the page (col None = the whole row). Rows and columns are found in
        the page image (ocrsa.geometry); a block with several tables falls back to the whole block."""
        from ..export import is_rtl
        from ..geometry import cached_bands, cell_rect
        from ..tables import html_to_grids

        if not self.doc:
            return
        page = self.doc.pages[self.page_index]
        if not (0 <= block_index < len(page.blocks)):
            return
        block = page.blocks[block_index]
        grids = html_to_grids(block.html)
        if not grids or table >= len(grids) or (len(grids) > 1):
            return self.focus_block(block_index)
        g = grids[table]
        path, sx, _ = self._page_image_scale(page)
        header = 0
        while (
            header < g.rows
            and any(c.row == header for c in g.cells)
            and all(c.header for c in g.cells if c.row == header)
        ):
            header += 1
        bbox = tuple(v * sx for v in block.bbox)
        rows, cols = cached_bands(str(path), bbox, g.rows, g.cols, header)
        if col is None:
            x0, y0, x1, y1 = (
                bbox[0],
                rows[min(row, len(rows) - 1)][0],
                bbox[2],
                rows[min(row, len(rows) - 1)][1],
            )
        else:
            cell = next((c for c in g.cells if c.row <= row < c.row + c.rowspan and c.col <= col < c.col + c.colspan),
                        None)  # fmt: skip
            r, k, rs, cs = (cell.row, cell.col, cell.rowspan, cell.colspan) if cell else (row, col, 1, 1)
            x0, y0, x1, y1 = cell_rect(rows, cols, r, k, rs, cs, rtl=is_rtl(block.text))
        self.view.focus(QRectF(x0, y0, x1 - x0, y1 - y0))

    # ------------------------------------------------------------------ opening files
    def open_dialog(self) -> None:
        exts = " ".join(f"*{e}" for e in sorted(SUPPORTED))
        paths, _ = QFileDialog.getOpenFileNames(self, t("open"), self.cfg.last_dir, f"PDF / images ({exts})")
        if paths:
            self.open_paths([Path(p) for p in paths])

    def open_paths(self, paths: list[Path], show_first: bool = True) -> None:
        """Open the first file in the viewer; the others are added to the library one after another. Files go into
        the library folder on show (or the one a watched folder named for them)."""
        paths = [p for p in paths if p.suffix.lower() in SUPPORTED]
        if not paths:
            return
        for p in paths:
            self.open_targets.setdefault(_path_key(p), self.library.current_folder())
        if self._busy():
            existing = {_path_key(p) for p in self.open_queue}
            added = [p for p in paths if _path_key(p) not in existing]
            self.open_queue.extend(added)
            if added:
                self.status_label.setText(t("queued_files", n=len(self.open_queue)))
            return
        if show_first:
            self.cfg.last_dir = str(paths[0].parent)
            self.cfg.save()
        self.open_queue = list(paths[1:])
        self._start_open(paths[0], show=show_first)

    def open_path(self, path: Path) -> None:
        self.open_paths([path])

    def _start_open(self, path: Path, show: bool) -> None:
        self.opener = OpenWorker(path, get_engine(self.cfg.engine).render_dpi)
        self.opener.progress.connect(lambda d, tot: (self.progress.setRange(0, tot), self.progress.setValue(d),
                                                     self.status_label.setText(t("opening", done=d, total=tot))))  # fmt: skip
        self.opener.opened.connect(lambda doc, s=show: self._opened(doc, s))
        self.opener.failed.connect(self._open_failed)
        self.progress.show()
        self.status_label.setText(path.name)
        self.opener.start()
        self._update_buttons()

    def _opened(self, doc: Document, show: bool) -> None:
        self.progress.hide()
        self.opener = _finished(self.opener)
        self._file_opened(doc)
        if show:
            self._show_doc(doc)
        if self.open_queue:
            self._start_open(self.open_queue.pop(0), show=False)
        else:
            self.library.refresh()
            if self.watch_to_read:
                QTimer.singleShot(0, self._read_watched)
        self._update_buttons()

    # ------------------------------------------------------------------ library folders, watched folders
    def _file_opened(self, doc: Document) -> None:
        """Put a newly opened document in its library folder; a watched folder's file is also queued for reading."""
        from ..folders import Folders

        key = _path_key(Path(doc.source)) if doc.source else ""
        name = self.open_targets.pop(key, "")
        watched = key in self.watched_paths
        self.watched_paths.discard(key)
        if not name and not watched:
            return
        folders = Folders.load()
        if name and folders.get(name) is not None:
            folders.move(doc.folder, name)
        if watched:
            folders.mark_seen(doc.folder)
            if not doc.done:
                self.watch_to_read.append(doc.folder)
        folders.save()

    def _check_watched(self) -> None:
        """Every 30 s: files that arrived in watched Windows folders are added to their library folder and read."""
        from ..folders import Folders

        if self._busy() or (self.asker and self.asker.isRunning()):
            return
        if self.watch_to_read:
            self._read_watched()
            return
        new = Folders.load().new_watched_files()
        if not new:
            return
        for path, name in new:
            key = _path_key(path)
            self.open_targets[key] = name
            self.watched_paths.add(key)
        self.status_label.setText(t("watch_found", n=len(new)))
        self.open_paths([p for p, _ in new], show_first=False)

    def _read_watched(self) -> None:
        if not self.watch_to_read or self._busy() or (self.asker and self.asker.isRunning()):
            return
        folders, self.watch_to_read = self.watch_to_read, []
        self.read_all(folders)

    def _open_failed(self, message: str) -> None:
        self.progress.hide()
        self.opener = _finished(self.opener)
        self.status_label.setText("")
        QMessageBox.warning(self, t("error"), message)
        if self.open_queue:
            self._start_open(self.open_queue.pop(0), show=False)
        self._update_buttons()

    def _show_doc(self, doc: Document, page: int = 0, block: int = -1) -> None:
        if self.doc and self.doc.folder != doc.folder:
            self.doc.save()
        self.doc = doc
        self.doc_title_label.setText(doc.name)
        self.doc_title_label.setToolTip(doc.name)
        self.status_label.setText("")
        self.stack.setCurrentIndex(1)
        self._fill_thumbs()
        self.page_index = -1
        self.thumbs.setCurrentRow(min(page, len(doc.pages) - 1))
        if block >= 0:
            self._card_clicked(block)
        self._update_buttons()

    def _fill_thumbs(self) -> None:
        self.thumbs.clear()
        for p in self.doc.pages:
            try:
                pix = QPixmap(str(thumbnail_path(self.doc.folder, p)))
            except OSError:
                pix = QPixmap()
            self.thumbs.addItem(QListWidgetItem(QIcon(pix), ""))
        self._refresh_thumb_labels()

    def _refresh_thumb_labels(self) -> None:
        if not self.doc:
            return
        for i, p in enumerate(self.doc.pages):
            item = self.thumbs.item(i)
            if item:
                mark = {"done": " ✓", "error": " !"}.get(p.status, "")
                item.setText(t("page_n", n=i + 1) + mark)

    def go_page(self, index: int) -> None:
        if self.doc and 0 <= index < len(self.doc.pages):
            self.thumbs.setCurrentRow(index)

    def show_page(self, index: int) -> None:
        if not self.doc or not (0 <= index < len(self.doc.pages)):
            return
        self.page_index = index
        page = self.doc.pages[index]
        low_thresh = self._check_threshold()
        low_count = sum(
            1
            for b in page.blocks
            if b.confidence is not None
            and b.confidence < low_thresh
            and not b.edited
            and b.label != "picture"
        )
        if self.cfg.check_marks and low_count > 0:
            self.warn_badge.setText(t("low_conf_page", n=low_count))
            self.warn_badge.show()
        else:
            self.warn_badge.hide()
        self.view.show_page(str(self.doc.page_image(page)), page, low_thresh)
        self._on_zoom_changed(self.view.zoom_percent())
        self.panel.show_page(page, low_thresh)
        self.page_label.setText(t("page_of", n=index + 1, total=len(self.doc.pages)))
        self.btn_prev.setEnabled(index > 0)
        self.btn_next.setEnabled(index < len(self.doc.pages) - 1)

    def _card_clicked(self, index: int) -> None:
        self.view.select(index)
        self.panel.select(index)

    def _save_doc(self) -> None:
        self._editing_snapshot_saved = False
        if self.doc:
            self.doc.save()
            self.library.invalidate_index()
            page = self.doc.pages[self.page_index]
            self.view.show_page(str(self.doc.page_image(page)), page, self._check_threshold())

    # ------------------------------------------------------------------ undo / redo & block editing
    def _push_undo(self) -> None:
        if not self.doc:
            return
        key = (self.doc.folder, self.page_index)
        stack = self._undo.setdefault(key, [])
        stack.append(copy.deepcopy(self.doc.pages[self.page_index].blocks))
        if len(stack) > 30:
            stack.pop(0)
        self._redo.pop(key, None)

    def _on_block_edited(self, _index: int) -> None:
        if not self._editing_snapshot_saved:
            self._push_undo()
            self._editing_snapshot_saved = True
        self.save_timer.start()

    def _on_block_relabeled(self, index: int, new_label: str) -> None:
        if not self.doc:
            return
        page = self.doc.pages[self.page_index]
        if not (0 <= index < len(page.blocks)):
            return
        self._push_undo()
        page.blocks[index].label = new_label
        page.blocks[index].edited = True
        self.doc.save()
        self.library.invalidate_index()
        self.show_page(self.page_index)

    def _on_block_deleted(self, index: int) -> None:
        if not self.doc:
            return
        page = self.doc.pages[self.page_index]
        if not (0 <= index < len(page.blocks)):
            return
        self._push_undo()
        page.blocks.pop(index)
        self.doc.save()
        self.library.invalidate_index()
        self.show_page(self.page_index)

    def _on_block_merged(self, index: int) -> None:
        if not self.doc:
            return
        page = self.doc.pages[self.page_index]
        if not (0 <= index < len(page.blocks) - 1):
            return
        self._push_undo()
        a, b = page.blocks[index], page.blocks[index + 1]
        a.html = f"{a.html}<br/>{b.html}" if a.html and b.html else (a.html or b.html)
        a.bbox = (
            min(a.bbox[0], b.bbox[0]),
            min(a.bbox[1], b.bbox[1]),
            max(a.bbox[2], b.bbox[2]),
            max(a.bbox[3], b.bbox[3]),
        )
        a.edited = True
        page.blocks.pop(index + 1)
        self.doc.save()
        self.library.invalidate_index()
        self.show_page(self.page_index)

    def _on_block_added(self) -> None:
        if not self.doc:
            return
        page = self.doc.pages[self.page_index]
        self._push_undo()
        page.blocks.append(
            Block("text", (0.0, 0.0, float(page.width), float(page.height)), html_lib.escape(""), edited=True)
        )
        self.doc.save()
        self.show_page(self.page_index)
        self.panel.select(len(page.blocks) - 1)

    def undo_edit(self) -> None:
        if not self.doc or self.stack.currentIndex() != 1:
            return
        key = (self.doc.folder, self.page_index)
        stack = self._undo.get(key)
        if not stack:
            return
        page = self.doc.pages[self.page_index]
        self._redo.setdefault(key, []).append(copy.deepcopy(page.blocks))
        page.blocks = stack.pop()
        self._editing_snapshot_saved = False
        self.doc.save()
        self.library.invalidate_index()
        self.show_page(self.page_index)

    def redo_edit(self) -> None:
        if not self.doc or self.stack.currentIndex() != 1:
            return
        key = (self.doc.folder, self.page_index)
        stack = self._redo.get(key)
        if not stack:
            return
        page = self.doc.pages[self.page_index]
        self._undo.setdefault(key, []).append(copy.deepcopy(page.blocks))
        page.blocks = stack.pop()
        self._editing_snapshot_saved = False
        self.doc.save()
        self.library.invalidate_index()
        self.show_page(self.page_index)

    # ------------------------------------------------------------------ rotate / deskew / single page / crop
    def rotate_current_page(self, clockwise: bool) -> None:
        from ..preprocess import rotate_page

        if not self.doc or self._busy():
            return
        rotate_page(self.doc, self.page_index, clockwise=clockwise)
        self._fill_thumbs()
        self.thumbs.setCurrentRow(self.page_index)
        self.library.invalidate_index()
        self.status_label.setText(t("rotated_notice"))

    def deskew_current_page(self) -> None:
        from ..preprocess import deskew_page

        if not self.doc or self._busy():
            return
        angle = deskew_page(self.doc, self.page_index)
        if angle == 0.0:
            self.status_label.setText(t("deskew_none"))
            return
        self._fill_thumbs()
        self.thumbs.setCurrentRow(self.page_index)
        self.library.invalidate_index()
        self.status_label.setText(t("deskew_done", angle=angle))

    def _toggle_area_mode(self, on: bool) -> None:
        self.view.set_crop_mode(on)
        self.crop_bar.setVisible(on)

    def _reader_for(self, engine_id: str | None = None) -> Reader | None:
        eid = engine_id or self.cfg.engine
        engine = get_engine(eid)
        if not engine.installed:
            self._offer_download(engine)
            return None
        if self.asker and self.asker.isRunning():
            return None
        self._free_vram_for_heavy(keep="reader")
        tables = self.cfg.table_engine if self.cfg.table_engine != engine.id and engine.route_tables else ""
        if tables and not get_engine(tables).installed:
            tables = ""
        key = f"{engine.id}+{tables}+{self.cfg.check_marks}+{self.cfg.hardware_mode}+{self.cfg.ocr_gpu_layers}+{self.cfg.ocr_parallel}+{self.cfg.auto_deskew}"
        if key not in self.readers:
            for other in self.readers.values():
                other.stop()
            self.readers[key] = Reader(
                engine.id, tables or None, confidence=self.cfg.check_marks, cfg=self.cfg
            )
        return self.readers[key]

    def reread_current_page(self, engine_id: str | None = None) -> None:
        if not self.doc or self._busy():
            return
        reader = self._reader_for(engine_id)
        if reader is None:
            return
        self._push_undo()
        self.page_worker = ReadPageWorker(reader, self.doc, self.page_index)
        self.page_worker.finished_ok.connect(self._page_reread_done)
        self.page_worker.failed.connect(self._page_reread_failed)
        self.progress.setRange(0, 0)
        self.progress.show()
        self.status_label.setText(t("starting"))
        self.page_worker.start()
        self._update_buttons()

    def _page_reread_done(self, idx: int, seconds: float) -> None:
        self.progress.hide()
        self.progress.setRange(0, 100)
        self.page_worker = _finished(self.page_worker)
        self._refresh_thumb_labels()
        self.show_page(idx)
        self.library.invalidate_index()
        self.status_label.setText(t("done_in", n=1, s=round(seconds)))
        self._update_buttons()

    def _page_reread_failed(self, message: str) -> None:
        self.progress.hide()
        self.progress.setRange(0, 100)
        self.page_worker = _finished(self.page_worker)
        self.status_label.setText("")
        self._update_buttons()
        QMessageBox.warning(self, t("error"), message)

    def _on_region_selected(self, box) -> None:
        self.act_area.setChecked(False)
        if not self.doc or self._busy():
            return
        reader = self._reader_for(None)
        if reader is None:
            return
        self.region_worker = RegionWorker(reader, self.doc, self.page_index, box)
        self.region_worker.finished_ok.connect(self._region_done)
        self.region_worker.failed.connect(self._region_failed)
        self.progress.setRange(0, 0)
        self.progress.show()
        self.status_label.setText(t("starting"))
        self.region_worker.start()
        self._update_buttons()

    def _region_done(self, idx: int, blocks: list) -> None:
        self.progress.hide()
        self.progress.setRange(0, 100)
        self.region_worker = _finished(self.region_worker)
        if self.doc and blocks:
            self._push_undo()
            self.doc.pages[idx].blocks.extend(blocks)
            self.doc.pages[idx].status = "done"
            self.doc.save()
            self.library.invalidate_index()
            self.show_page(idx)
            self.status_label.setText(t("region_added", n=len(blocks)))
        else:
            self.status_label.setText(t("region_empty"))
        self._update_buttons()

    def _region_failed(self, message: str) -> None:
        self.progress.hide()
        self.progress.setRange(0, 100)
        self.region_worker = _finished(self.region_worker)
        self.status_label.setText("")
        self._update_buttons()
        QMessageBox.warning(self, t("error"), message)

    # ------------------------------------------------------------------ reading
    def settings_dialog(self) -> None:
        from ..embed import model_path
        from .settings import SettingsDialog

        was = self.cfg.meaning_search
        dlg = SettingsDialog(self, self.cfg, open_llm=self.llm_settings_dialog, busy=self._busy())
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        if self.doc and self.stack.currentIndex() == 1:
            self.show_page(self.page_index)  # the "check below" threshold may have changed
        if self.cfg.meaning_search != was:
            if not self.cfg.meaning_search and self.embedder:
                self.embedder.stop()
                self.embedder = None
            self.library.invalidate_index()  # rebuilt with or without meaning on the next search
            if self.cfg.meaning_search and model_path() is None:
                self.download_meaning()
        routes = get_engine(self.cfg.engine).route_tables  # the tuned Surya reads tables itself
        if routes and self.cfg.table_engine and not get_engine(self.cfg.table_engine).installed:
            self.download_table_engine()

    def download_table_engine(self) -> None:
        """Offer the table engine's model (dots.mocr) so pages with tables can be read again with it."""
        from ..models import download_engine

        engine = get_engine(self.cfg.table_engine)
        if (self.downloader and self.downloader.isRunning()) or QMessageBox.question(
            self,
            t("download_title"),
            t("tables_download_q", name=engine_title(engine.id), mb=engine.files.size_mb),
        ) != QMessageBox.StandardButton.Yes:
            return
        self.downloader = FileDownloadWorker(lambda p, c: download_engine(engine, p, c))
        self.progress.setRange(0, 1000)
        self.progress.show()
        self.downloader.progress.connect(lambda d, tot: (
            self.progress.setValue(int(1000 * d / tot) if tot else 0),
            self.status_label.setText(t("downloading", name=engine_title(engine.id), done=f"{d / 1e6:,.0f}", total=f"{tot / 1e6:,.0f}")),
        ))  # fmt: skip
        self.downloader.finished_ok.connect(self._table_dl_done)
        self.downloader.failed.connect(self._table_dl_failed)
        self.downloader.start()

    def _table_dl_done(self) -> None:
        self.progress.hide()
        self.downloader = _finished(self.downloader)
        self.status_label.setText("")

    def _table_dl_failed(self, message: str) -> None:
        self.progress.hide()
        self.downloader = _finished(self.downloader)
        if message:
            QMessageBox.warning(self, t("error"), message)

    def _free_vram_for_heavy(self, keep: str = "") -> None:
        """Release models that compete for VRAM. On lite/medium machines (or whenever the embedder uses GPU),
        unload the embedder too so OCR and Ask never fight over limited memory."""
        if keep != "llm" and self.llm:
            self.llm.stop()
        if keep != "reader":
            for r in self.readers.values():
                r.stop()
        if keep != "embedder" and self.embedder is not None:
            hw = detect_hardware()
            mode = self.cfg.hardware_mode if self.cfg.hardware_mode != "auto" else hw.profile
            if (mode in ("lite", "medium") or getattr(self.embedder, "gpu_layers", 0) > 0) and (
                self.meaner is None or not self.meaner.isRunning()
            ):
                self.embedder.stop()

    def _reader(self) -> Reader | None:
        return self._reader_for(None)

    def _check_threshold(self) -> float:
        """Blocks below this confidence get an orange box; 0 = none (Settings: marks switched off)."""
        return self.cfg.low_confidence if self.cfg.check_marks else 0.0

    def read_or_stop(self) -> None:
        if self.worker and self.worker.isRunning():
            self.worker.cancel.set()
            self.btn_read.setEnabled(False)
            return
        if not self.doc or (reader := self._reader()) is None:
            return
        redo = self.doc.done
        overwrite = False
        edited = sum(1 for p in self.doc.pages if any(b.edited for b in p.blocks))
        if redo and edited:
            box = QMessageBox(
                QMessageBox.Icon.Question, t("read_again"), t("edited_pages_q", n=edited), parent=self
            )
            keep = box.addButton(t("keep_edits"), QMessageBox.ButtonRole.AcceptRole)
            again = box.addButton(t("read_edited_too"), QMessageBox.ButtonRole.DestructiveRole)
            box.addButton(t("cancel"), QMessageBox.ButtonRole.RejectRole)
            box.setDefaultButton(keep)
            box.exec()
            if box.clickedButton() not in (keep, again):
                return
            overwrite = box.clickedButton() is again
        self.worker = ReadWorker(reader, self.doc, redo=redo, overwrite_edits=overwrite)
        self.worker.engine_ready.connect(
            lambda: self.status_label.setText(t("reading", done=0, total=len(self.doc.pages)))
        )
        self.worker.page_done.connect(self._page_done)
        self.worker.finished_ok.connect(self._read_finished)
        self.worker.failed.connect(self._read_failed)
        self.progress.setRange(0, len(self.doc.pages))
        self.progress.setValue(0 if redo else sum(1 for p in self.doc.pages if p.status == "done"))
        self.progress.show()
        self.status_label.setText(t("starting"))
        self.worker.start()
        self._update_buttons()

    def read_all(self, folders: list[str] | None = None) -> None:
        folders = folders or self.library.unread_folders()
        if not folders or self._busy() or (reader := self._reader()) is None:
            return
        self.worker = QueueWorker(reader, folders)
        self.worker.doc_started.connect(
            lambda n, tot, name: self.status_label.setText(t("queue_doc", n=n, total=tot, name=name))
        )
        self.worker.page_done.connect(
            lambda d, tot: (self.progress.setRange(0, tot), self.progress.setValue(d))
        )
        self.worker.finished_ok.connect(self._queue_finished)
        self.worker.failed.connect(self._read_failed)
        self.progress.show()
        self.status_label.setText(t("starting"))
        self.worker.start()
        self.btn_read.setText(t("stop"))
        self.btn_read.setEnabled(True)

    def _drain_open_queue(self) -> None:
        if self.open_queue and not self._busy():
            self._start_open(self.open_queue.pop(0), show=False)

    def _queue_finished(self, pages: int, stopped: bool) -> None:
        self.progress.hide()
        self.worker = _finished(self.worker)
        self.status_label.setText(t("stopped") if stopped else t("queue_done", n=pages))
        self.library.refresh()
        self._drain_open_queue()
        self._update_buttons()

    def _page_done(self, index: int, done: int, total: int) -> None:
        self.progress.setValue(done)
        self.status_label.setText(t("reading", done=done, total=total))
        self._refresh_thumb_labels()
        if index == self.page_index:
            self.show_page(index)

    def _read_finished(self, seconds: float, stopped: bool) -> None:
        self.progress.hide()
        n = sum(1 for p in self.doc.pages if p.status == "done")
        self.status_label.setText(t("stopped") if stopped else t("done_in", n=n, s=round(seconds)))
        self._refresh_thumb_labels()
        self.show_page(self.page_index)
        self.worker = _finished(self.worker)
        self.library.invalidate_index()
        self._drain_open_queue()
        self._update_buttons()

    def _read_failed(self, message: str) -> None:
        self.progress.hide()
        self.worker = _finished(self.worker)
        self._drain_open_queue()
        self._update_buttons()
        QMessageBox.warning(self, t("error"), message)

    def _offer_download(self, engine) -> None:
        answer = QMessageBox.question(
            self,
            t("download_title"),
            t("download_body", name=engine_title(engine.id), mb=engine.files.size_mb),
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.downloader = DownloadWorker(engine)
        self.progress.setRange(0, 1000)
        self.progress.show()
        self.downloader.progress.connect(lambda d, tot: (
            self.progress.setValue(int(1000 * d / tot) if tot else 0),
            self.status_label.setText(t("downloading", name=engine_title(engine.id), done=f"{d / 1e6:,.0f}", total=f"{tot / 1e6:,.0f}")),
        ))  # fmt: skip
        self.downloader.finished_ok.connect(self._engine_dl_done)
        self.downloader.failed.connect(self._engine_dl_failed)
        self.downloader.start()

    def _engine_dl_done(self) -> None:
        self.progress.hide()
        self.downloader = _finished(self.downloader)
        self.status_label.setText("")
        self.read_or_stop()

    def _engine_dl_failed(self, message: str) -> None:
        self.progress.hide()
        self.downloader = _finished(self.downloader)
        if message:
            QMessageBox.warning(self, t("error"), message)

    # ------------------------------------------------------------------ meaning search
    def _embedder(self):
        """The meaning-search model, if switched on and downloaded (not started here)."""
        from ..embed import Embedder, model_path

        if not self.cfg.meaning_search or model_path() is None:
            return None
        if self.embedder is None:
            self.embedder = Embedder()
        return self.embedder

    def _index_built(self, index) -> None:
        """A new search index: add meaning search in the background (word search works meanwhile)."""
        from ..embed import model_path

        if not self.cfg.meaning_search:
            self.library.set_meaning_state("disabled")
            return
        if model_path() is None:
            self.library.set_meaning_state("off")
            return
        if not index.entries or (self.meaner and self.meaner.isRunning()):
            return
        self.meaner = MeaningWorker(index, self._embedder())
        self.meaner.progress.connect(lambda d, tot: self.library.set_meaning_state(
            "busy", t("meaning_busy", done=d, total=tot)) if tot else None)  # fmt: skip
        self.meaner.finished_ok.connect(self._meaning_ready)
        self.meaner.failed.connect(self._meaning_failed)
        self.library.set_meaning_state("busy", t("meaning_busy", done=0, total="…"))
        self.meaner.start()

    def _meaning_failed(self, message: str) -> None:
        self.meaner = _finished(self.meaner)
        self.library.set_meaning_state("disabled")
        self.status_label.setText(message)

    def _meaning_ready(self, index) -> None:
        self.meaner = _finished(self.meaner)
        if index is not self.library._index:  # the library changed meanwhile: do the new index
            if self.library._index is not None:
                self._index_built(self.library._index)
            return
        self.library.set_meaning_state("ready", t("meaning_ready"))
        if self.library.search_box.text().strip():
            self.library.run_search()  # show the blended results for what's already typed

    def download_meaning(self) -> None:
        from ..embed import SIZE_MB, download

        if self.meaning_dl and self.meaning_dl.isRunning():
            return
        if QMessageBox.question(self, t("meaning_title"), t("meaning_download_q", mb=SIZE_MB)) != (
            QMessageBox.StandardButton.Yes
        ):
            return
        self.meaning_dl = FileDownloadWorker(download)
        self.progress.setRange(0, 1000)
        self.progress.show()
        self.meaning_dl.progress.connect(lambda d, tot: (
            self.progress.setValue(int(1000 * d / tot) if tot else 0),
            self.status_label.setText(t("downloading", name=t("meaning_title"), done=f"{d / 1e6:,.0f}",
                                        total=f"{tot / 1e6:,.0f}")),
        ))  # fmt: skip
        self.meaning_dl.finished_ok.connect(self._meaning_downloaded)
        self.meaning_dl.failed.connect(self._meaning_dl_failed)
        self.meaning_dl.start()

    def _meaning_dl_failed(self, message: str) -> None:
        self.progress.hide()
        self.meaning_dl = _finished(self.meaning_dl)
        if message:
            QMessageBox.warning(self, t("error"), message)

    def _meaning_downloaded(self) -> None:
        self.progress.hide()
        self.status_label.setText("")
        self.meaning_dl = _finished(self.meaning_dl)
        self.cfg.meaning_search = True
        self.cfg.save()
        if self.library._index is not None:
            self._index_built(self.library._index)

    # ------------------------------------------------------------------ ask
    def _update_model_label(self) -> None:
        c = self.cfg
        if c.llm_mode == "external":
            text = f"{c.llm_model or t('llm_loaded_model')} · {c.llm_url}"
        elif c.llm_gguf:
            text = f"{Path(c.llm_gguf).stem} · {t('llm_builtin_short')}"
        else:
            text = t("llm_none")
        self.library.set_model_label(f"{t('llm_model')}: {text}")

    def llm_settings_dialog(self) -> bool:
        if LLMSettingsDialog(self, self.cfg).exec() != QDialog.DialogCode.Accepted:
            return False
        if self.llm and self.llm.key != LocalLLM.from_config(self.cfg).key:
            self.llm.stop()  # new model or settings: load it fresh on the next question
            self.llm = None
        self._update_model_label()
        return True

    def ask(self, question: str) -> None:
        if self.asker and self.asker.isRunning():
            return
        builtin = self.cfg.llm_mode != "external"
        if builtin:
            if self.worker and self.worker.isRunning():
                self.library.set_ask_status(t("ask_wait_reading"))
                return
            if not self.cfg.llm_gguf and not (self.llm_settings_dialog() and self.cfg.llm_gguf):
                return
        index = self.library.index()
        if not index.entries:
            self.library.set_ask_status(t("ask_no_docs"))
            return
        if builtin:
            self._free_vram_for_heavy(keep="llm")
            fresh = LocalLLM.from_config(self.cfg)
            if self.llm is None or self.llm.key != fresh.key:
                if self.llm:
                    self.llm.stop()
                self.llm = fresh
        self.asker = AskWorker(
            question,
            index,
            dataclasses.replace(self.cfg),
            self.llm if builtin else None,
            embedder=self._embedder(),
            history=self.library.ask_history(),
        )
        self.asker.status.connect(lambda key: self.library.set_ask_status(t(f"ask_{key}")))
        self.asker.partial.connect(self.library.show_partial)
        self.asker.finished_ok.connect(self._ask_finished)
        self.asker.failed.connect(self._ask_failed)
        self.library.set_asking(True)
        self.library.set_ask_status(t("ask_searching"))
        self.asker.start()
        self._update_buttons()

    def stop_ask(self) -> None:
        if self.asker and self.asker.isRunning():
            self.asker.cancel.set()

    def _ask_finished(self, answer, seconds: float) -> None:
        stopped = self.asker.cancel.is_set() if self.asker else False
        self.asker = _finished(self.asker)
        self.library.set_asking(False)
        self.library.show_answer(answer)
        self.library.set_ask_status(t("ask_stopped") if stopped else t("ask_done_in", s=round(seconds)))
        self._update_buttons()

    def _ask_failed(self, message: str) -> None:
        self.asker = _finished(self.asker)
        self.library.set_asking(False)
        self.library.set_ask_status("")
        self._update_buttons()
        QMessageBox.warning(self, t("error"), message)

    # ------------------------------------------------------------------ output
    def copy_all(self) -> None:
        if self.doc:
            QGuiApplication.clipboard().setText(to_text(self.doc))

    def copy_page(self) -> None:
        if self.doc:
            QGuiApplication.clipboard().setText(self.doc.pages[self.page_index].text)

    def save_table(self, block_index: int, fmt: str) -> None:
        from ..tables import html_to_grids

        if not self.doc:
            return
        block = self.doc.pages[self.page_index].blocks[block_index]
        grids = html_to_grids(block.html)
        n_table = sum(1 for b in self.doc.pages[self.page_index].blocks[: block_index + 1] if b.is_table)
        name = f"{Path(self.doc.name).stem} - {t('page_n', n=self.page_index + 1)} - {n_table}.{fmt}"
        folder = Path(self.doc.source).parent if self.doc.source else Path.home()
        path, _ = QFileDialog.getSaveFileName(self, t("save_table"), str(folder / name),
                                              f"{TABLE_FORMATS[fmt]} (*.{fmt})")  # fmt: skip
        if not path:
            return
        try:
            save_tables(grids, path, rtl=is_rtl(block.text))
        except OSError as e:
            QMessageBox.warning(self, t("error"), str(e))
            return
        self.status_label.setText(t("table_saved", file=Path(path).name))

    def export_dialog(self) -> None:
        if not self.doc or not self.btn_export.isEnabled():
            return
        if self.exporter and self.exporter.isRunning():
            return
        dlg = ExportDialog(self, self.cfg.export_formats, str(Path(self.doc.source).parent), self.cfg.redact)
        if dlg.exec() != QDialog.DialogCode.Accepted or not dlg.chosen():
            return
        self.cfg.export_formats = dlg.chosen()
        self.cfg.redact = dlg.redact.isChecked()
        self.cfg.save()
        self.btn_export.setEnabled(False)
        self.progress.setRange(0, 0)
        self.progress.show()
        self.status_label.setText(t("exporting"))
        self.exporter = ExportWorker(self.doc, dlg.folder, dlg.chosen(), redact=self.cfg.redact)
        self.exporter.finished_ok.connect(self._export_finished)
        self.exporter.failed.connect(self._export_failed)
        self.exporter.start()

    def _export_finished(self, paths: list[str], masked: int) -> None:
        self.progress.hide()
        self.progress.setRange(0, 100)
        self.exporter = _finished(self.exporter)
        names = ", ".join(Path(p).name for p in paths)
        note = (" · " + t("masked_n", n=masked)) if self.cfg.redact else ""
        self.status_label.setText(t("saved_to", files=names) + note)
        self._update_buttons()

    def _export_failed(self, message: str) -> None:
        self.progress.hide()
        self.progress.setRange(0, 100)
        self.exporter = _finished(self.exporter)
        self.status_label.setText("")
        self._update_buttons()
        QMessageBox.warning(self, t("error"), message)

    def batch_export_dialog(self) -> None:
        folders = self.library.exportable_folders()
        if not folders or self._busy():
            return
        dlg = ExportDialog(
            self, self.cfg.export_formats, self.cfg.last_dir or str(Path.home()), self.cfg.redact
        )
        if dlg.exec() != QDialog.DialogCode.Accepted or not dlg.chosen():
            return
        self.cfg.export_formats = dlg.chosen()
        self.cfg.redact = dlg.redact.isChecked()
        self.cfg.last_dir = dlg.folder
        self.cfg.save()
        self.progress.setRange(0, len(folders))
        self.progress.setValue(0)
        self.progress.show()
        self.batch_exporter = BatchExportWorker(folders, dlg.folder, dlg.chosen(), redact=self.cfg.redact)
        self.batch_exporter.progress.connect(
            lambda d, tot, name: (
                self.progress.setValue(d),
                self.status_label.setText(t("batch_export_progress", done=d, total=tot, name=name)),
            )
        )
        self.batch_exporter.finished_ok.connect(self._batch_export_finished)
        self.batch_exporter.failed.connect(self._batch_export_failed)
        self.batch_exporter.start()
        self._update_buttons()

    def _batch_export_finished(self, docs: int, files: int) -> None:
        self.progress.hide()
        self.batch_exporter = _finished(self.batch_exporter)
        self.status_label.setText(t("batch_export_done", docs=docs, files=files))
        self._update_buttons()

    def _batch_export_failed(self, message: str) -> None:
        self.progress.hide()
        self.batch_exporter = _finished(self.batch_exporter)
        self.status_label.setText("")
        self._update_buttons()
        QMessageBox.warning(self, t("error"), message)

    def toggle_theme(self) -> None:
        new_theme = "light" if theme.current_theme() == "dark" else "dark"
        self.cfg.ui_theme = new_theme
        self.cfg.save()
        app = QApplication.instance()
        if app is not None:
            theme.apply_theme(app, new_theme)
        self.library.retranslate()
        self._rebuild_tools_menu()
        self._update_icons()
        if self.doc and self.stack.currentIndex() == 1:
            self.show_page(self.page_index)

    def toggle_lang(self) -> None:
        self.cfg.ui_lang = "en" if i18n.LANG == "ar" else "ar"
        self.cfg.save()
        i18n.set_lang(self.cfg.ui_lang)
        self._retranslate()

    # ------------------------------------------------------------------ drag & drop, closing
    def dragEnterEvent(self, e) -> None:
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e) -> None:
        paths = []
        for url in e.mimeData().urls():
            p = Path(url.toLocalFile())
            paths += sorted(f for f in p.iterdir() if f.suffix.lower() in SUPPORTED) if p.is_dir() else [p]
        self.open_paths(paths)

    def closeEvent(self, e) -> None:
        for w in (self.worker, self.downloader, self.asker):
            if w and w.isRunning():
                w.cancel.set()
                w.wait(30000)
        if self.opener and self.opener.isRunning():
            self.opener.wait(30000)
        if self.exporter and self.exporter.isRunning():
            self.exporter.wait(30000)
        if self.page_worker and self.page_worker.isRunning():
            self.page_worker.wait(30000)
        if self.region_worker and self.region_worker.isRunning():
            self.region_worker.wait(30000)
        if self.batch_exporter and self.batch_exporter.isRunning():
            self.batch_exporter.cancel.set()
            self.batch_exporter.wait(30000)
        if self.meaning_dl and self.meaning_dl.isRunning():
            self.meaning_dl.cancel.set()
            self.meaning_dl.wait(30000)
        if self.doc:
            self.doc.save()
        for r in self.readers.values():
            r.stop()
        if self.llm:
            self.llm.stop()
        if self.meaner and self.meaner.isRunning():
            self.meaner.wait(60000)
        if self.embedder:
            self.embedder.stop()
        super().closeEvent(e)


def _install_error_hook() -> None:
    """Under pythonw nobody sees a traceback, so a broken button would just do nothing. Log every unexpected
    error to data/logs/app.log and tell the user."""
    import datetime
    import traceback

    from .. import data_dir

    showing = []

    def hook(kind, value, tb) -> None:
        text = "".join(traceback.format_exception(kind, value, tb))
        log = data_dir() / "logs" / "app.log"
        try:
            log.parent.mkdir(parents=True, exist_ok=True)
            with log.open("a", encoding="utf-8") as f:
                f.write(f"--- {datetime.datetime.now():%Y-%m-%d %H:%M:%S} OCRSA {__version__}\n{text}\n")
        except OSError:
            pass
        sys.__stderr__ and sys.__stderr__.write(text)
        if not showing and QApplication.instance():
            showing.append(1)
            try:
                QMessageBox.warning(
                    None, t("error"), t("unexpected_error", e=f"{kind.__name__}: {value}", log=log)
                )
            finally:
                showing.clear()

    sys.excepthook = hook


def main() -> int:
    _install_error_hook()
    app = QApplication(sys.argv)
    app.setApplicationName("OCRSA")
    app.setWindowIcon(theme.make_app_icon())
    win = MainWindow()
    theme.apply_theme(app, win.cfg.ui_theme)
    win.show()
    if (
        not win.cfg.onboarding_done
        and not any(eng.installed for eng in all_engines().values())
        and os.environ.get("QT_QPA_PLATFORM") != "offscreen"
    ):
        from .onboarding import OnboardingDialog

        OnboardingDialog(win, win.cfg).exec()
    files = [Path(a) for a in sys.argv[1:] if Path(a).suffix.lower() in SUPPORTED]
    if files:
        win.open_paths(files)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
