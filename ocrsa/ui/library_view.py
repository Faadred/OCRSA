"""Home screen: sleek sidebar with dynamic folder list, responsive FlowLayout document cards, Search, and Ask."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QPoint, QRect, QSize, Qt, QUrl, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLayout,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from ..ask import Answer, cited_numbers, link_citations
from ..document import Document
from ..folders import Folders
from ..loader import document_folder, library_documents, thumbnail_path
from ..search import Hit, Index
from . import theme
from .i18n import t


class FlowLayout(QLayout):
    """Responsive wrapping grid layout that respects Qt's LTR/RTL layout direction."""

    def __init__(
        self, parent: QWidget | None = None, margin: int = 0, h_spacing: int = 16, v_spacing: int = 16
    ):
        super().__init__(parent)
        self._items: list = []
        self._h_space = h_spacing
        self._v_space = v_spacing
        self.setContentsMargins(margin, margin, margin, margin)

    def addItem(self, item) -> None:
        self._items.append(item)

    def horizontalSpacing(self) -> int:
        return self._h_space

    def verticalSpacing(self) -> int:
        return self._v_space

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, index: int):
        if 0 <= index < len(self._items):
            return self._items[index]
        return None

    def takeAt(self, index: int):
        if 0 <= index < len(self._items):
            return self._items.pop(index)
        return None

    def expandingDirections(self) -> Qt.Orientation:
        return Qt.Orientation(0)

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        return self._do_layout(QRect(0, 0, width, 0), test_only=True)

    def setGeometry(self, rect: QRect) -> None:
        super().setGeometry(rect)
        self._do_layout(rect, test_only=False)

    def sizeHint(self) -> QSize:
        return self.minimumSize()

    def minimumSize(self) -> QSize:
        size = QSize()
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        m = self.contentsMargins()
        size += QSize(m.left() + m.right(), m.top() + m.bottom())
        return size

    def _do_layout(self, rect: QRect, test_only: bool) -> int:
        m = self.contentsMargins()
        effective = rect.adjusted(m.left(), m.top(), -m.right(), -m.bottom())
        avail_w = max(1, effective.width())
        parent = self.parentWidget()
        rtl = parent.layoutDirection() == Qt.LayoutDirection.RightToLeft if parent is not None else False

        rows: list[list[tuple]] = []
        row: list[tuple] = []
        x_used = 0
        for item in self._items:
            wid = item.widget()
            if wid is not None and not wid.isVisibleTo(parent):
                continue
            sz = item.sizeHint()
            need = sz.width() if not row else (self._h_space + sz.width())
            if row and x_used + need > avail_w:
                rows.append(row)
                row = [(item, sz)]
                x_used = sz.width()
            else:
                row.append((item, sz))
                x_used += need
        if row:
            rows.append(row)

        y = effective.y()
        for r in rows:
            line_h = max(sz.height() for _, sz in r)
            if not test_only:
                if rtl:
                    x = effective.right() + 1
                    for item, sz in r:
                        x -= sz.width()
                        item.setGeometry(QRect(QPoint(x, y), sz))
                        x -= self._h_space
                else:
                    x = effective.x()
                    for item, sz in r:
                        item.setGeometry(QRect(QPoint(x, y), sz))
                        x += sz.width() + self._h_space
            y += line_h + self._v_space
        if rows:
            y -= self._v_space
        return y - rect.y() + m.bottom()


def _pretty_title(name: str) -> str:
    """Display filename cleanly: drop redundant .pdf suffix and turn underscores into soft spaces."""
    p = Path(name)
    stem = p.stem if p.suffix.lower() in {".pdf", ".png", ".jpg", ".jpeg", ".tif", ".tiff", ".webp"} else name
    return " ".join(stem.replace("_", " ").split()) or name


def _rounded_pixmap(src: QPixmap, max_w: int, max_h: int, radius: int = 6) -> QPixmap:
    """Scale thumbnail smoothly and apply crisp rounded corners."""
    if src.isNull():
        return QPixmap()
    scaled = src.scaled(
        max_w,
        max_h,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )
    out = QPixmap(scaled.size())
    out.fill(Qt.GlobalColor.transparent)
    p = QPainter(out)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    path = QPainterPath()
    path.addRoundedRect(0, 0, scaled.width(), scaled.height(), radius, radius)
    p.setClipPath(path)
    p.drawPixmap(0, 0, scaled)
    p.end()
    return out


class DocCard(QFrame):
    """Elevated document card with rounded cover preview, corner checkbox, 2-line title, and status pill."""

    open_requested = Signal(str)
    tick_toggled = Signal(str, bool)
    menu_requested = Signal(str, QPoint)

    CARD_W = 214
    CARD_H = 306
    COVER_H = 172

    def __init__(self, doc: Document, ticked: bool = False, parent: QWidget | None = None):
        super().__init__(parent)
        self.doc_folder = doc.folder
        self.setObjectName("doc_card")
        self.setFixedSize(self.CARD_W, self.CARD_H)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(doc.name)
        self.setProperty("ticked", "true" if ticked else "false")

        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(9)

        # Rounded thumbnail cover well
        self.cover = QFrame(objectName="doc_cover")
        self.cover.setFixedHeight(self.COVER_H)
        cover_lay = QVBoxLayout(self.cover)
        cover_lay.setContentsMargins(10, 10, 10, 10)
        cover_lay.setSpacing(0)
        thumb_lbl = QLabel(alignment=Qt.AlignmentFlag.AlignCenter)
        thumb_lbl.setStyleSheet("background: transparent; border: none;")
        if doc.pages:
            try:
                pm = QPixmap(str(thumbnail_path(doc.folder, doc.pages[0])))
                rounded = _rounded_pixmap(pm, self.CARD_W - 48, self.COVER_H - 20, radius=5)
                if not rounded.isNull():
                    thumb_lbl.setPixmap(rounded)
            except OSError:
                pass
        if thumb_lbl.pixmap() is None or thumb_lbl.pixmap().isNull():
            thumb_lbl.setPixmap(theme.icon("file-text", theme.MUTED, 36).pixmap(36, 36))
        cover_lay.addWidget(thumb_lbl, 1)
        lay.addWidget(self.cover)

        # Subtle floating checkbox in top-corner of the cover well
        self.chk = QCheckBox(self.cover)
        self.chk.setChecked(ticked)
        self.chk.setToolTip(t("select_doc_tip"))
        self.chk.setCursor(Qt.CursorShape.PointingHandCursor)
        self.chk.setFixedSize(20, 20)
        self.chk.setStyleSheet("background: transparent; border: none; spacing: 0px;")
        self.chk.toggled.connect(self._on_tick)
        self._place_checkbox()

        # Full 2-line readable title wrapped natively by Qt/HarfBuzz (zero clipping in Arabic or English)
        self.title_lbl = QLabel(objectName="doc_title")
        self.title_lbl.setWordWrap(True)
        self.title_lbl.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeading)
        pretty = _pretty_title(doc.name)
        if len(pretty) > 58:
            pretty = pretty[:57].rstrip() + "…"
        self.title_lbl.setText(pretty)
        self.title_lbl.setMinimumHeight(48)
        lay.addWidget(self.title_lbl, 1)

        # Bottom row: colored status pill
        foot = QHBoxLayout()
        foot.setContentsMargins(0, 0, 0, 0)
        foot.setSpacing(6)
        done = sum(1 for p in doc.pages if p.status == "done")
        total = len(doc.pages)
        is_done = total > 0 and done == total
        pill_text = (
            t("pages_badge_done", done=done, total=total)
            if is_done
            else t("pages_badge_unread", done=done, total=total)
        )
        self.pill = QLabel(pill_text)
        self.pill.setObjectName("status_pill_done" if is_done else "status_pill_unread")
        foot.addWidget(self.pill)
        foot.addStretch(1)
        lay.addLayout(foot)

    def _place_checkbox(self) -> None:
        rtl = self.layoutDirection() == Qt.LayoutDirection.RightToLeft
        cw = self.CARD_W - 24
        x = 8 if rtl else max(8, cw - 28)
        self.chk.move(x, 8)
        self.chk.raise_()

    def resizeEvent(self, e) -> None:
        super().resizeEvent(e)
        self._place_checkbox()

    def _on_tick(self, checked: bool) -> None:
        self.setProperty("ticked", "true" if checked else "false")
        self.style().unpolish(self)
        self.style().polish(self)
        self.tick_toggled.emit(self.doc_folder, checked)

    def mouseReleaseEvent(self, e) -> None:
        if e.button() == Qt.MouseButton.LeftButton:
            pos_in_cover = self.cover.mapFrom(self, e.position().toPoint())
            if self.chk.geometry().adjusted(-6, -6, 6, 6).contains(pos_in_cover):
                return
            self.open_requested.emit(self.doc_folder)
            return
        super().mouseReleaseEvent(e)

    def contextMenuEvent(self, e) -> None:
        self.menu_requested.emit(self.doc_folder, e.globalPos())


class LibraryView(QWidget):
    open_doc = Signal(str)  # document folder
    open_hit = Signal(object)  # Hit
    open_files = Signal()
    read_all = Signal()
    ask_requested = Signal(str)  # question
    ask_stop = Signal()
    llm_settings = Signal()
    remove_doc = Signal(str)  # document folder
    index_built = Signal(object)  # a fresh Index (the window adds meaning search to it)
    get_meaning = Signal()  # "download the meaning-search model"
    batch_export_requested = Signal()
    settings_requested = Signal()
    theme_toggled = Signal()
    lang_toggled = Signal()

    def __init__(self):
        super().__init__()
        self.docs: list[Document] = []
        self.folders = Folders()
        self.current = ""  # the folder shown ("" = all documents)
        self.ticked: set[str] = set()  # document folders ticked for search/ask (kept across folders)
        self._index: Index | None = None
        self._sources: dict[int, Hit] = {}
        self._history: list[tuple[str, str]] = []
        self._asking = False
        self._folder_buttons: dict[str, QPushButton] = {}
        self._folder_group = QButtonGroup(self)
        self._folder_group.setExclusive(True)
        self._cards: list[DocCard] = []

        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        # ---- Slim Sidebar (Brand + Primary CTA + Navigation + Dynamic Folders + Footer)
        self.sidebar = QWidget(objectName="sidebar")
        self.sidebar.setFixedWidth(256)
        sb = QVBoxLayout(self.sidebar)
        sb.setContentsMargins(16, 18, 16, 16)
        sb.setSpacing(4)

        brand_row = QHBoxLayout()
        brand_row.setContentsMargins(4, 2, 4, 2)
        brand_row.setSpacing(10)
        brand_mark = QLabel()
        brand_mark.setPixmap(theme.make_app_icon().pixmap(28, 28))
        brand_mark.setFixedSize(28, 28)
        brand_name = QLabel("OCRSA")
        brand_name.setStyleSheet("font-size: 13.5pt; font-weight: 700; letter-spacing: 0.4px;")
        brand_row.addWidget(brand_mark)
        brand_row.addWidget(brand_name)
        brand_row.addStretch(1)
        sb.addLayout(brand_row)
        sb.addSpacing(12)

        self.btn_open = QPushButton(objectName="primary", clicked=lambda: self.open_files.emit())
        self.btn_open.setFixedHeight(42)
        self.btn_open.setIconSize(QSize(20, 20))
        self.btn_open.setCursor(Qt.CursorShape.PointingHandCursor)
        sb.addWidget(self.btn_open)
        sb.addSpacing(10)

        nav_group = QButtonGroup(self)
        self.btn_nav_lib = QPushButton(objectName="nav", checkable=True, checked=True)
        self.btn_nav_search = QPushButton(objectName="nav", checkable=True)
        self.btn_nav_ask = QPushButton(objectName="nav", checkable=True)
        for idx, btn in enumerate((self.btn_nav_lib, self.btn_nav_search, self.btn_nav_ask)):
            btn.setFixedHeight(40)
            btn.setIconSize(QSize(20, 20))
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            nav_group.addButton(btn, idx)
            btn.clicked.connect(lambda _=False, i=idx: self._show_section(i))
            sb.addWidget(btn)

        sb.addSpacing(12)
        sb.addWidget(QFrame(objectName="hsep"))
        sb.addSpacing(10)

        fl_head = QHBoxLayout()
        fl_head.setContentsMargins(6, 0, 2, 2)
        self.folders_title = QLabel(objectName="muted")
        self.folders_title.setStyleSheet("font-size: 9pt; font-weight: 600;")
        self.btn_new_folder = QPushButton(objectName="icon_btn", clicked=lambda: self.new_folder())
        self.btn_new_folder.setIconSize(QSize(18, 18))
        self.btn_new_folder.setFixedSize(30, 30)
        self.btn_new_folder.setCursor(Qt.CursorShape.PointingHandCursor)
        fl_head.addWidget(self.folders_title, 1)
        fl_head.addWidget(self.btn_new_folder)
        sb.addLayout(fl_head)

        # Dynamic button list inside a frameless scroll area: ZERO scrollbar unless folders genuinely overflow!
        self.folders_scroll = QScrollArea(objectName="folders_scroll")
        self.folders_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.folders_scroll.setWidgetResizable(True)
        self.folders_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.folders_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.folders_body = QWidget(objectName="folders_body")
        self.folders_layout = QVBoxLayout(self.folders_body)
        self.folders_layout.setContentsMargins(0, 2, 0, 2)
        self.folders_layout.setSpacing(3)
        self.folders_layout.addStretch(1)
        self.folders_scroll.setWidget(self.folders_body)
        sb.addWidget(self.folders_scroll, 1)

        sb.addWidget(QFrame(objectName="hsep"))
        sb.addSpacing(6)

        self.btn_settings = QPushButton(
            objectName="sidebar_foot", clicked=lambda: self.settings_requested.emit()
        )
        self.btn_settings.setFixedHeight(38)
        self.btn_settings.setIconSize(QSize(18, 18))
        self.btn_settings.setCursor(Qt.CursorShape.PointingHandCursor)
        sb.addWidget(self.btn_settings)

        foot_row = QHBoxLayout()
        foot_row.setSpacing(6)
        self.btn_theme = QPushButton(objectName="sidebar_foot", clicked=lambda: self.theme_toggled.emit())
        self.btn_theme.setFixedHeight(38)
        self.btn_theme.setIconSize(QSize(18, 18))
        self.btn_theme.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_lang = QPushButton(objectName="sidebar_foot", clicked=lambda: self.lang_toggled.emit())
        self.btn_lang.setFixedHeight(38)
        self.btn_lang.setIconSize(QSize(18, 18))
        self.btn_lang.setCursor(Qt.CursorShape.PointingHandCursor)
        foot_row.addWidget(self.btn_theme, 1)
        foot_row.addWidget(self.btn_lang, 1)
        sb.addLayout(foot_row)

        # ---- Full-Width Main Stack (0: Library Cards, 1: Search, 2: Ask)
        self.tabs = QStackedWidget()

        # Page 0: Full-canvas responsive FlowLayout card grid
        lib_page = QWidget()
        ll = QVBoxLayout(lib_page)
        ll.setContentsMargins(32, 26, 32, 20)
        ll.setSpacing(18)

        head_row = QHBoxLayout()
        head_row.setSpacing(12)
        title_col = QVBoxLayout()
        title_col.setSpacing(4)
        title_line = QHBoxLayout()
        title_line.setSpacing(10)
        self.title = QLabel(objectName="heading")
        self.title.setStyleSheet("font-size: 20pt; font-weight: 700;")
        self.count_pill = QLabel(objectName="muted")
        self.count_pill.setStyleSheet("font-size: 10pt; font-weight: 500; padding-top: 6px;")
        title_line.addWidget(self.title)
        title_line.addWidget(self.count_pill)
        title_line.addStretch(1)
        self.hint = QLabel(objectName="muted", wordWrap=True)
        self.hint.setStyleSheet("font-size: 9.5pt;")
        title_col.addLayout(title_line)
        title_col.addWidget(self.hint)
        head_row.addLayout(title_col, 1)

        actions_row = QHBoxLayout()
        actions_row.setSpacing(8)
        self.filter_box = QLineEdit(clearButtonEnabled=True)
        self.filter_box.setMinimumWidth(240)
        self.filter_box.setMaximumWidth(290)
        self.filter_box.setFixedHeight(38)
        self._filter_action = self.filter_box.addAction(
            theme.icon("search", theme.MUTED, 16), QLineEdit.ActionPosition.LeadingPosition
        )
        self.filter_box.textChanged.connect(lambda _: self._fill_docs())
        self.btn_read_all = QPushButton(clicked=lambda: self.read_all.emit())
        self.btn_read_all.setFixedHeight(38)
        self.btn_read_all.setIconSize(QSize(18, 18))
        self.btn_batch_export = QPushButton(
            objectName="tool", clicked=lambda: self.batch_export_requested.emit()
        )
        self.btn_batch_export.setFixedHeight(38)
        self.btn_batch_export.setIconSize(QSize(18, 18))
        actions_row.addWidget(self.filter_box)
        actions_row.addWidget(self.btn_read_all)
        actions_row.addWidget(self.btn_batch_export)
        head_row.addLayout(actions_row)
        ll.addLayout(head_row)

        self.docs_scroll = QScrollArea(objectName="docs_scroll")
        self.docs_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.docs_scroll.setWidgetResizable(True)
        self.docs_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.docs_canvas = QWidget(objectName="docs_canvas")
        self.docs_canvas.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.MinimumExpanding)
        self.cards_flow = FlowLayout(self.docs_canvas, margin=4, h_spacing=14, v_spacing=14)
        self.docs_empty_label = QLabel(
            objectName="hint", wordWrap=True, alignment=Qt.AlignmentFlag.AlignCenter
        )
        self.docs_empty_label.hide()
        ll.addWidget(self.docs_empty_label)
        self.docs_scroll.setWidget(self.docs_canvas)
        self.docs_scroll.setToolTip(t("library_tip"))
        ll.addWidget(self.docs_scroll, 1)
        self.tabs.addWidget(lib_page)

        # Scope line shared above Search
        scope_row = QHBoxLayout()
        self.scope_label = QLabel(objectName="muted")
        self.btn_clear_ticks = QPushButton(objectName="tool", clicked=self.clear_ticks)
        self.btn_clear_ticks.hide()
        scope_row.addWidget(self.scope_label, 1)
        scope_row.addWidget(self.btn_clear_ticks)

        # Page 1: Focused Search view
        search_tab = QWidget()
        right = QVBoxLayout(search_tab)
        right.setContentsMargins(32, 26, 32, 20)
        right.setSpacing(12)
        right.addLayout(scope_row)
        self.search_box = QLineEdit(clearButtonEnabled=True)
        self.search_box.setFixedHeight(42)
        self._search_action = self.search_box.addAction(
            theme.icon("search", theme.MUTED, 18), QLineEdit.ActionPosition.LeadingPosition
        )
        self.search_box.returnPressed.connect(self.run_search)
        self.results = QListWidget(wordWrap=True)
        self.results.setSpacing(4)
        self.results.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.results.itemClicked.connect(lambda it: self.open_hit.emit(it.data(Qt.ItemDataRole.UserRole)))
        self.results_note = QLabel(objectName="muted", wordWrap=True)
        meaning_row = QHBoxLayout()
        self.meaning_note = QLabel(objectName="muted")
        self.btn_meaning = QPushButton(objectName="tool", clicked=lambda: self.get_meaning.emit())
        self.btn_meaning.hide()
        self.meaning_note.hide()
        meaning_row.addWidget(self.meaning_note)
        meaning_row.addWidget(self.btn_meaning)
        meaning_row.addStretch(1)
        right.addWidget(self.search_box)
        right.addLayout(meaning_row)
        right.addWidget(self.results_note)
        right.addWidget(self.results, 1)
        self.tabs.addWidget(search_tab)

        # Page 2: Focused Ask view
        self.tabs.addWidget(self._build_ask_tab())

        lay.addWidget(self.sidebar)
        lay.addWidget(QFrame(objectName="vsep"))
        lay.addWidget(self.tabs, 1)
        self.retranslate()

    def _show_section(self, idx: int) -> None:
        self.tabs.setCurrentIndex(idx)
        for i, b in enumerate((self.btn_nav_lib, self.btn_nav_search, self.btn_nav_ask)):
            b.setChecked(i == idx)
        self.update_icons()
        if idx == 1:
            self.search_box.setFocus()
        elif idx == 2:
            self.ask_box.setFocus()

    def update_icons(self) -> None:
        """Refresh crisp Lucide SVG icons for the active theme and nav state."""
        self.btn_open.setIcon(theme.icon("plus", theme.ACCENT_INK, 20))
        for idx, (btn, name) in enumerate(
            ((self.btn_nav_lib, "library"), (self.btn_nav_search, "search"), (self.btn_nav_ask, "ask"))
        ):
            col = theme.ACCENT if self.tabs.currentIndex() == idx else theme.MUTED
            btn.setIcon(theme.icon(name, col, 20))
        self.btn_new_folder.setIcon(theme.icon("folder-plus", theme.MUTED, 18))
        self.btn_settings.setIcon(theme.icon("settings", theme.MUTED, 18))
        theme_icon = "sun" if theme.current_theme() == "dark" else "moon"
        self.btn_theme.setIcon(theme.icon(theme_icon, theme.MUTED, 18))
        self.btn_lang.setIcon(theme.icon("globe", theme.MUTED, 18))
        self.btn_read_all.setIcon(theme.icon("play", theme.TEXT, 18))
        self.btn_batch_export.setIcon(theme.icon("download", theme.TEXT, 18))
        self._filter_action.setIcon(theme.icon("search", theme.MUTED, 16))
        self._search_action.setIcon(theme.icon("search", theme.MUTED, 18))
        for name, btn in self._folder_buttons.items():
            col = theme.ACCENT if name == self.current else theme.MUTED
            btn.setIcon(theme.icon("folder" if name else "library", col, 18))

    def retranslate(self) -> None:
        from . import i18n

        self.sidebar.setProperty("dir", "rtl" if i18n.LANG == "ar" else "ltr")
        for w in (
            self.sidebar,
            self.btn_nav_lib,
            self.btn_nav_search,
            self.btn_nav_ask,
            self.btn_settings,
            self.btn_theme,
            self.btn_lang,
        ):
            w.style().unpolish(w)
            w.style().polish(w)
        self.title.setText(self.current or t("library"))
        self.hint.setText(t("drop_hint").replace("\n", " · "))
        self.filter_box.setPlaceholderText(t("filter_docs"))
        self.btn_open.setText("  " + t("open_files"))
        self.btn_read_all.setText(" " + t("read_all"))
        self.btn_batch_export.setText(" " + t("batch_export"))
        self.btn_new_folder.setToolTip(t("folder_new"))
        self.folders_title.setText(t("folders_heading"))
        self.btn_nav_lib.setText("  " + t("library"))
        self.btn_nav_search.setText("  " + t("nav_search"))
        self.btn_nav_ask.setText("  " + t("nav_ask"))
        self.btn_settings.setText("  " + t("settings"))
        self.btn_theme.setText(
            "  " + (t("theme_light") if theme.current_theme() == "dark" else t("theme_dark"))
        )
        self.btn_theme.setToolTip(t("theme_toggle_tip"))
        self.btn_lang.setText("  " + t("lang_toggle"))
        self.btn_new_chat.setText(t("new_chat"))
        self.btn_clear_ticks.setText(t("scope_clear"))
        self.btn_meaning.setText(t("meaning_get", mb=639))
        self.btn_meaning.setToolTip(t("meaning_get_tip"))
        self.search_box.setPlaceholderText(t("search_placeholder"))
        if not self.search_box.text().strip():
            self.results_note.setText(t("search_hint"))
        if not self._sources and not self._asking:
            self._show_ask_hint()
        self.docs_scroll.setToolTip(t("library_tip"))
        self.ask_box.setPlaceholderText(t("ask_placeholder"))
        self.btn_ask.setText(t("stop") if self._asking else t("ask"))
        self.btn_llm.setText(t("llm_settings"))
        self.ask_note.setText(t("ask_note"))
        self.sources_title.setText(t("ask_sources"))
        self.refresh()
        self.update_icons()

    def refresh(self) -> None:
        """Reload the library (after opening, reading, editing or moving documents)."""
        self.docs = library_documents()
        self.folders = Folders.load()
        if self.current and self.folders.get(self.current) is None:
            self.current = ""
        present = {d.folder for d in self.docs}
        self.ticked &= present
        self._index = None
        self._fill_folders()
        self._fill_docs()
        unread = sum(1 for d in self.docs if not d.done)
        self.btn_read_all.setVisible(unread > 0)
        self.btn_read_all.setEnabled(unread > 0)
        self.btn_read_all.setText(" " + t("read_all") + (f" ({unread})" if unread else ""))
        self.btn_batch_export.setEnabled(bool(self.exportable_folders()))
        self.title.setText(self.current or t("library"))
        self.update_icons()

    def exportable_folders(self) -> list[str]:
        """Read documents in the current scope (ticked -> shown folder -> all)."""
        sc = self.scope()
        return [
            d.folder
            for d in self.docs
            if (sc is None or d.folder in sc) and any(p.status == "done" for p in d.pages)
        ]

    def focus_doc_for_ask(self, doc_folder: str) -> None:
        """Scope Ask to a single document and focus the question input."""
        self.ticked = {doc_folder}
        self._fill_docs()
        self._update_scope()
        self._show_section(2)

    def _clear_folder_buttons(self) -> None:
        for btn in self._folder_buttons.values():
            self._folder_group.removeButton(btn)
            self.folders_layout.removeWidget(btn)
            btn.hide()
            btn.setParent(None)
            btn.deleteLater()
        self._folder_buttons.clear()

    def _fill_folders(self) -> None:
        self._clear_folder_buttons()
        all_folders = [d.folder for d in self.docs]
        items = [("", t("folders_all", n=len(self.docs)), "")]
        for f in self.folders.folders:
            label = t("folder_item", name=_isolate(f.name), n=self.folders.count(f.name, all_folders))
            items.append((f.name, label + (f" · {t('folder_watched')}" if f.watch else ""), f.watch))
        for idx, (name, label, watch) in enumerate(items):
            btn = QPushButton("  " + label, objectName="folder_btn")
            btn.setCheckable(True)
            btn.setChecked(name == self.current)
            btn.setFixedHeight(38)
            btn.setIconSize(QSize(18, 18))
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            if watch:
                btn.setToolTip(t("folder_watch_tip", path=watch))
            btn.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            btn.clicked.connect(lambda _=False, n=name: self._select_folder(n))
            btn.customContextMenuRequested.connect(
                lambda pos, n=name, b=btn: self._folder_menu(b.mapToGlobal(pos), n)
            )
            self._folder_group.addButton(btn)
            self.folders_layout.insertWidget(idx, btn)
            self._folder_buttons[name] = btn
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def _select_folder(self, name: str) -> None:
        self.current = name
        if self.tabs.currentIndex() != 0:
            self._show_section(0)
        self.title.setText(self.current or t("library"))
        self._fill_docs()
        self._scope_changed()
        self.update_icons()

    def _clear_cards(self) -> None:
        while self.cards_flow.count():
            item = self.cards_flow.takeAt(0)
            w = item.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        self._cards.clear()

    def _fill_docs(self) -> None:
        self._clear_cards()
        docs = self.shown_docs()
        self.count_pill.setText(t("doc_count", n=len(docs)))
        if not docs:
            q = self.filter_box.text().strip()
            msg = t("no_docs_match") if q else (t("empty_folder") if self.current else t("drop_hint"))
            self.docs_empty_label.setText(msg)
            self.docs_empty_label.show()
            self.docs_scroll.hide()
        else:
            self.docs_empty_label.hide()
            self.docs_scroll.show()
            for doc in docs:
                card = DocCard(doc, ticked=doc.folder in self.ticked, parent=self.docs_canvas)
                card.open_requested.connect(self.open_doc.emit)
                card.tick_toggled.connect(self._on_card_ticked)
                card.menu_requested.connect(self._doc_menu)
                self.cards_flow.addWidget(card)
                self._cards.append(card)
        self.docs_canvas.updateGeometry()
        self._update_scope()

    def shown_docs(self) -> list[Document]:
        q = self.filter_box.text().strip().lower()
        docs = (
            self.docs
            if not self.current
            else [d for d in self.docs if self.folders.folder_of(d.folder) == self.current]
        )
        if q:
            docs = [d for d in docs if q in d.name.lower()]
        return docs

    def current_folder(self) -> str:
        """The folder new files go into (the one shown; "" = none)."""
        return self.current

    # ------------------------------------------------------------------ scope (where Search and Ask look)
    def scope(self) -> set[str] | None:
        """Document folders to search: the ticked ones, else the shown folder's, else None (everything)."""
        if self.ticked:
            return set(self.ticked)
        if self.current:
            return {d.folder for d in self.shown_docs()}
        return None

    def _update_scope(self) -> None:
        if self.ticked:
            text = t("scope_ticked", n=len(self.ticked))
        elif self.current:
            text = t("scope_folder", name=_isolate(self.current), n=len(self.shown_docs()))
        else:
            text = t("scope_all", n=len(self.docs))
        self.scope_label.setText(text)
        self.btn_clear_ticks.setVisible(bool(self.ticked))
        if self._index is not None:
            self._index.scope = self.scope()

    def _scope_changed(self) -> None:
        self._update_scope()
        if self.search_box.text().strip():
            self.run_search()

    def clear_ticks(self) -> None:
        self.ticked.clear()
        self._fill_docs()
        self._scope_changed()

    def _on_card_ticked(self, folder: str, checked: bool) -> None:
        if checked:
            self.ticked.add(folder)
        else:
            self.ticked.discard(folder)
        self._scope_changed()

    # ------------------------------------------------------------------ folders
    def _ask_name(self, title: str, text: str = "") -> str:
        name, ok = QInputDialog.getText(self, title, t("folder_name_q"), text=text)
        return " ".join(name.split()) if ok else ""

    def new_folder(self, move: str | None = None) -> str:
        """Ask for a name and create the folder (and move a document into it). Returns the name, "" if cancelled."""
        name = self._ask_name(t("folder_new"))
        if not name:
            return ""
        if self.folders.get(name) is not None and move is None:
            QMessageBox.information(self, t("folder_new"), t("folder_exists", name=name))
            return ""
        self.folders.create(name)
        if move:
            self.folders.move(move, name)
        self.folders.save()
        if move is None:
            self.current = name  # show the new (empty) folder: files opened now go into it
        self.refresh()
        return name

    def move_doc(self, doc_folder: str, name: str) -> None:
        self.folders.move(doc_folder, name)
        self.folders.save()
        self.refresh()

    def _rename_folder(self, old: str) -> None:
        new = self._ask_name(t("folder_rename"), old)
        if not new or new == old:
            return
        try:
            self.folders.rename(old, new)
        except ValueError:
            QMessageBox.information(self, t("folder_rename"), t("folder_exists", name=new))
            return
        self.folders.save()
        if self.current == old:
            self.current = new
        self.refresh()

    def _delete_folder(self, name: str) -> None:
        n = self.folders.count(name, [d.folder for d in self.docs])
        if QMessageBox.question(self, t("folder_delete"), t("folder_delete_q", name=name, n=n)) != (
            QMessageBox.StandardButton.Yes
        ):
            return
        self.folders.delete(name)
        self.folders.save()
        if self.current == name:
            self.current = ""
        self.refresh()
        self._scope_changed()

    def _watch_folder(self, name: str) -> None:
        f = self.folders.get(name)
        path = QFileDialog.getExistingDirectory(
            self, t("folder_watch"), (f.watch if f else "") or str(Path.home())
        )
        if not path:
            return
        path = str(Path(path))
        self.folders.set_watch(name, path)
        existing = [p for p, folder in self.folders.new_watched_files(now=float("inf")) if folder == name]
        if existing:
            box = QMessageBox(
                QMessageBox.Icon.Question,
                t("folder_watch"),
                t("watch_existing_q", n=len(existing), path=path),
                parent=self,
            )
            add = box.addButton(t("watch_add_existing"), QMessageBox.ButtonRole.AcceptRole)
            box.addButton(t("watch_only_new"), QMessageBox.ButtonRole.RejectRole)
            box.setDefaultButton(add)
            box.exec()
            if box.clickedButton() is not add:
                for p in existing:
                    self.folders.mark_seen(document_folder(p))
        self.folders.save()
        self.refresh()
        QMessageBox.information(self, t("folder_watch"), t("watch_set", name=name, path=path))

    def _unwatch_folder(self, name: str) -> None:
        self.folders.set_watch(name, "")
        self.folders.save()
        self.refresh()

    def _folder_menu(self, global_pos: QPoint, name: str) -> None:
        menu = QMenu(self)
        if name:
            f = self.folders.get(name)
            menu.addAction(t("folder_rename"), lambda: self._rename_folder(name))
            menu.addAction(
                t("folder_watch_change") if f and f.watch else t("folder_watch"),
                lambda: self._watch_folder(name),
            )
            if f and f.watch:
                menu.addAction(t("folder_unwatch"), lambda: self._unwatch_folder(name))
            menu.addSeparator()
            menu.addAction(
                theme.icon("trash", theme.ERR, 16),
                t("folder_delete"),
                lambda: self._delete_folder(name),
            )
        else:
            menu.addAction(
                theme.icon("folder-plus", theme.TEXT, 16),
                t("folder_new_menu"),
                lambda: self.new_folder(),
            )
        menu.exec(global_pos)

    def unread_folders(self) -> list[str]:
        return [d.folder for d in self.docs if not d.done]

    def invalidate_index(self) -> None:
        self._index = None

    def run_search(self) -> None:
        query = self.search_box.text().strip()
        self.results.clear()
        if not query:
            self.results_note.setText(t("search_hint"))
            return
        hits = self.index().search(query, limit=30)
        self.results_note.setText(t("results_n", n=len(hits)) if hits else t("no_results"))
        for h in hits:
            self.results.addItem(self._hit_item(h))

    def _hit_item(self, h: Hit, prefix: str = "") -> QListWidgetItem:
        where = t("page_n", n=h.page + 1) + (f" · {h.section}" if h.section else "")
        snippet = h.snippet if len(h.snippet) <= 300 else h.snippet[:300].rstrip() + "…"
        item = QListWidgetItem(f"{prefix}{h.doc_name} · {where}\n{snippet}")
        item.setData(Qt.ItemDataRole.UserRole, h)
        return item

    # ------------------------------------------------------------------ ask
    def _build_ask_tab(self) -> QWidget:
        tab = QWidget()
        v = QVBoxLayout(tab)
        v.setContentsMargins(32, 26, 32, 20)
        v.setSpacing(12)
        row = QHBoxLayout()
        self.ask_box = QLineEdit(clearButtonEnabled=True)
        self.ask_box.setFixedHeight(42)
        self.ask_box.returnPressed.connect(self._ask_clicked)
        self.btn_ask = QPushButton(objectName="primary", clicked=self._ask_clicked)
        self.btn_ask.setFixedHeight(42)
        row.addWidget(self.ask_box, 1)
        row.addWidget(self.btn_ask)
        model_row = QHBoxLayout()
        self.model_label = QLabel(objectName="muted")
        self.btn_new_chat = QPushButton(objectName="tool", clicked=self.clear_chat)
        self.btn_new_chat.hide()
        self.btn_llm = QPushButton(objectName="tool", clicked=lambda: self.llm_settings.emit())
        model_row.addWidget(self.model_label, 1)
        model_row.addWidget(self.btn_new_chat)
        model_row.addWidget(self.btn_llm)
        self.ask_status = QLabel(objectName="muted", wordWrap=True)
        self.answer_view = QTextBrowser(openLinks=False)
        self.answer_view.anchorClicked.connect(self._cite_clicked)
        self.sources_title = QLabel(objectName="muted")
        self.sources = QListWidget(wordWrap=True)
        self.sources.setSpacing(3)
        self.sources.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.sources.itemClicked.connect(lambda it: self.open_hit.emit(it.data(Qt.ItemDataRole.UserRole)))
        self.ask_note = QLabel(objectName="muted", wordWrap=True)
        v.addLayout(row)
        v.addLayout(model_row)
        v.addWidget(self.ask_status)
        v.addWidget(self.answer_view, 3)
        v.addWidget(self.sources_title)
        v.addWidget(self.sources, 2)
        v.addWidget(self.ask_note)
        self.sources_title.hide()
        self.sources.hide()
        return tab

    def _ask_clicked(self) -> None:
        if self._asking:
            self.ask_stop.emit()
            return
        question = self.ask_box.text().strip()
        if question:
            self.ask_requested.emit(question)

    def index(self) -> Index:
        """The search index of the whole library (SQLite-cached), set to the current scope."""
        if self._index is None:
            self._index = Index.from_library()
            self.index_built.emit(self._index)
        self._index.scope = self.scope()
        return self._index

    def set_meaning_state(self, state: str, text: str = "") -> None:
        """state: "off" (model missing: offer it), "busy" (preparing), "ready", "disabled"."""
        self.btn_meaning.setVisible(state == "off")
        self.meaning_note.setVisible(state in ("busy", "ready"))
        self.meaning_note.setText(text)

    def set_model_label(self, text: str) -> None:
        self.model_label.setText(text)

    def set_asking(self, asking: bool) -> None:
        self._asking = asking
        self.btn_ask.setText(t("stop") if asking else t("ask"))
        self.btn_ask.setObjectName("" if asking else "primary")
        self.btn_ask.style().unpolish(self.btn_ask)
        self.btn_ask.style().polish(self.btn_ask)
        self.btn_llm.setEnabled(not asking)
        if asking:
            self.answer_view.clear()
            self.sources.clear()
            self.sources.hide()
            self.sources_title.hide()

    def set_ask_status(self, text: str) -> None:
        self.ask_status.setText(text)

    def clear_chat(self) -> None:
        self._history.clear()
        self._sources.clear()
        self.btn_new_chat.hide()
        self.sources.clear()
        self.sources.hide()
        self.sources_title.hide()
        self._show_ask_hint()

    def ask_history(self) -> list[tuple[str, str]]:
        return list(self._history)

    def show_partial(self, text: str) -> None:
        if self._history:
            prev = "\n\n".join(f"Q: {q}\n{a}" for q, a in self._history[-3:])
            self.answer_view.setPlainText(f"{prev}\n\n---\n\n{text}")
        else:
            self.answer_view.setPlainText(text)
        bar = self.answer_view.verticalScrollBar()
        bar.setValue(bar.maximum())

    def show_answer(self, a: Answer) -> None:
        self._sources = dict(a.sources)
        if a.text.strip():
            self._history.append((a.question, a.text))
            self.btn_new_chat.setVisible(True)
        latest = link_citations(a.text, set(self._sources))
        if len(self._history) > 1:
            prior = "\n\n".join(f"**{q}**\n\n{ans}" for q, ans in self._history[-4:-1])
            self.answer_view.setMarkdown(f"{prior}\n\n---\n\n**{a.question}**\n\n{latest}")
        else:
            self.answer_view.setMarkdown(latest)
        bar = self.answer_view.verticalScrollBar()
        bar.setValue(bar.maximum())
        self.sources.clear()
        cited = [n for n in cited_numbers(a.text) if n in self._sources]
        rest = [n for n in self._sources if n not in cited]
        for n in cited + rest:
            item = self._hit_item(self._sources[n], prefix=f"[{n}] ")
            if n not in cited:
                item.setForeground(QColor(theme.MUTED))
                item.setToolTip(t("ask_not_cited"))
            self.sources.addItem(item)
        has = bool(self._sources)
        self.sources.setVisible(has)
        self.sources_title.setVisible(has)

    def _show_ask_hint(self) -> None:
        """What to do here, with example questions you can click (they're asked straight away)."""
        import html

        examples = "".join(
            f'<li><a href="ask:{html.escape(q, quote=True)}">{html.escape(q)}</a></li>'
            for q in t("ask_examples").split("|")
        )
        self.answer_view.setHtml(
            f'<p style="color:{theme.MUTED}">{html.escape(t("ask_hint"))}</p><ul>{examples}</ul>'
            f'<p style="color:{theme.MUTED}">{html.escape(t("ask_hint_cite"))}</p>'
        )

    def _cite_clicked(self, url: QUrl) -> None:
        if url.scheme() == "ask":
            self.ask_box.setText(url.path())
            self._ask_clicked()
            return
        if url.scheme() == "cite":
            hit = self._sources.get(int(url.path() or 0))
            if hit:
                self.open_hit.emit(hit)

    # ------------------------------------------------------------------ document menu
    def _doc_menu(self, folder: str, global_pos: QPoint) -> None:
        doc = next((d for d in self.docs if d.folder == folder), None)
        menu = QMenu(self)
        menu.addAction(
            theme.icon("file-text", theme.TEXT, 16), t("doc_open"), lambda: self.open_doc.emit(folder)
        )
        move = menu.addMenu(t("doc_move"))
        here = self.folders.folder_of(folder)
        for name in self.folders.names:
            act = move.addAction(name, lambda n=name: self.move_doc(folder, n))
            act.setCheckable(True)
            act.setChecked(name == here)
        if self.folders.names:
            act = move.addAction(t("doc_no_folder"), lambda: self.move_doc(folder, ""))
            act.setCheckable(True)
            act.setChecked(not here)
            move.addSeparator()
        move.addAction(
            theme.icon("folder-plus", theme.TEXT, 16),
            t("folder_new_menu"),
            lambda: self.new_folder(move=folder),
        )
        if doc and doc.source and Path(doc.source).exists():
            menu.addAction(
                theme.icon("folder", theme.TEXT, 16),
                t("doc_show_file"),
                lambda: _show_in_explorer(Path(doc.source)),
            )
        menu.addSeparator()
        menu.addAction(
            theme.icon("trash", theme.ERR, 16),
            t("doc_remove"),
            lambda: self.remove_doc.emit(folder),
        )
        menu.exec(global_pos)


def _isolate(text: str) -> str:
    """A name in its own direction (Unicode FSI ... PDI), so an Arabic folder name keeps its place in an English
    line ("المالية (2)", not "(2) المالية") and the other way round."""
    return chr(0x2068) + text + chr(0x2069)


def _show_in_explorer(path: Path) -> None:
    import subprocess

    subprocess.Popen(["explorer", "/select,", str(path)])
