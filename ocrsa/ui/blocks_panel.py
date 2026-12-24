"""The page's text as editable cards, one per block, in reading order.

Text blocks: a plain editor sized to its content, direction from its first letter (Arabic right-to-left).
Tables: an editable grid; merged cells stay merged. Every edit marks the block `edited`, so reading the page
again never overwrites it.
"""

from __future__ import annotations

import html as html_lib

from PySide6.QtCore import QSize, Qt, QTimer, Signal
from PySide6.QtGui import QGuiApplication, QTextOption
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..document import LABELS, Block, Page
from ..export import TABLE_FORMATS, is_rtl, table_tsv
from ..tables import Cell, grid_to_html, html_to_grids
from . import theme
from .i18n import t

MAX_COL_WIDTH = 230  # px; wider cells wrap


class AutoHeightEdit(QPlainTextEdit):
    def __init__(self, text: str):
        super().__init__(text)
        self.setObjectName("block_edit")
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setWordWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
        self.document().contentsChanged.connect(self._fit)
        QTimer.singleShot(0, self, self._fit)  # tied to self: cancelled if the card is replaced first

    def _fit(self) -> None:
        lines = self.document().size().height()
        h = int(lines * self.fontMetrics().lineSpacing() + 14)
        self.setFixedHeight(max(36, min(h, 900)))

    def resizeEvent(self, e) -> None:
        super().resizeEvent(e)
        self._fit()


class BlockCard(QFrame):
    clicked = Signal(int)
    changed = Signal(int)
    save_table = Signal(int, str)  # block index, format ("xlsx" | "csv" | "json")
    cell_clicked = Signal(int, int, int, int)  # block index, table number in the block, row, column (grid)
    relabeled = Signal(int, str)  # block index, new label
    deleted = Signal(int)  # block index
    merged = Signal(int)  # block index (merge with next)

    def __init__(self, index: int, block: Block, low_conf: float, can_merge: bool = False):
        super().__init__()
        self.setObjectName("card")
        self.index, self.block = index, block
        self.grids = []
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 10, 12, 10)
        lay.setSpacing(6)

        head = QHBoxLayout()
        head.setSpacing(8)
        chip = QPushButton(t(f"label_{block.label}"))
        chip.setObjectName("chip")
        chip.setCursor(Qt.CursorShape.PointingHandCursor)
        chip.setToolTip(t("change_label_tip"))
        c = theme.block_color(block.label)
        chip.setStyleSheet(
            f"background: rgba({c.red()},{c.green()},{c.blue()},0.18);"
            f"border: 1px solid rgba({c.red()},{c.green()},{c.blue()},0.45);"
            f"border-radius: 6px; padding: 2px 9px; font-size: 9pt; font-weight: 600;"
        )
        label_menu = QMenu(chip)
        for lbl in LABELS:
            act = label_menu.addAction(
                t(f"label_{lbl}"), lambda new=lbl: self.relabeled.emit(self.index, new)
            )
            act.setCheckable(True)
            act.setChecked(lbl == block.label)
        chip.setMenu(label_menu)
        head.addWidget(chip)
        self.status = QLabel()
        self.status.setObjectName("muted")
        head.addWidget(self.status)
        head.addStretch(1)
        lay.addLayout(head)
        self._update_status(low_conf)
        self._head = head

        if block.label == "picture":
            pass  # keep picture entries as a slim 1-line strip
        elif block.is_table and (grids := html_to_grids(block.html)):
            self.grids = grids
            self._add_table_buttons()
            for g in grids:
                lay.addWidget(self._table_widget(g))
        else:
            edit = AutoHeightEdit(block.text)
            rtl = is_rtl(block.text)
            edit.setLayoutDirection(Qt.LayoutDirection.RightToLeft if rtl else Qt.LayoutDirection.LeftToRight)
            opt = edit.document().defaultTextOption()
            opt.setTextDirection(Qt.LayoutDirection.RightToLeft if rtl else Qt.LayoutDirection.LeftToRight)
            edit.document().setDefaultTextOption(opt)
            edit.textChanged.connect(lambda e=edit: self._text_edited(e.toPlainText()))
            edit.installEventFilter(self)
            lay.addWidget(edit)

        btn_more = QPushButton(objectName="icon_btn")
        btn_more.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_more.setIcon(theme.icon("more", theme.MUTED, 18))
        btn_more.setIconSize(QSize(18, 18))
        btn_more.setFixedSize(30, 28)
        btn_more.setToolTip(t("block_actions"))
        more_menu = QMenu(btn_more)
        type_menu = more_menu.addMenu(t("block_type"))
        for lbl in LABELS:
            act = type_menu.addAction(t(f"label_{lbl}"), lambda new=lbl: self.relabeled.emit(self.index, new))
            act.setCheckable(True)
            act.setChecked(lbl == block.label)
        if can_merge:
            act_m = more_menu.addAction(
                theme.icon("merge", theme.TEXT, 16),
                t("merge_next"),
                lambda: self.merged.emit(self.index),
            )
            act_m.setToolTip(t("merge_next_tip"))
        more_menu.addSeparator()
        act_d = more_menu.addAction(
            theme.icon("trash", theme.ERR, 16),
            t("delete_block"),
            lambda: self.deleted.emit(self.index),
        )
        act_d.setToolTip(t("delete_block_tip"))
        btn_more.setMenu(more_menu)
        self._head.addWidget(btn_more)
        self.low_conf = low_conf

    def _add_table_buttons(self) -> None:
        self.btn_copy_table = QPushButton(t("copy_table"), objectName="tool")
        self.btn_copy_table.setToolTip(t("copy_table_tip"))
        self.btn_copy_table.clicked.connect(self._copy_table)
        save = QPushButton(t("save_table"), objectName="tool")
        menu = QMenu(save)
        for fmt, name in TABLE_FORMATS.items():
            menu.addAction(f"{name} (.{fmt})", lambda f=fmt: self.save_table.emit(self.index, f))
        save.setMenu(menu)
        self._head.addWidget(self.btn_copy_table)
        self._head.addWidget(save)

    def _copy_table(self) -> None:
        QGuiApplication.clipboard().setText(table_tsv(self.grids))
        self.btn_copy_table.setText(t("copied"))
        QTimer.singleShot(1500, self.btn_copy_table, lambda: self.btn_copy_table.setText(t("copy_table")))
        self.clicked.emit(self.index)

    def _update_status(self, low_conf: float) -> None:
        b = self.block
        bits = []
        is_low = (
            b.confidence is not None and b.confidence < low_conf and not b.edited and b.label != "picture"
        )
        if is_low:
            bits.append(t("low_conf", p=round(b.confidence * 100)))
        if b.edited:
            bits.append(t("edited"))
        self.status.setText(" · ".join(bits))
        self.status.setVisible(bool(bits))
        if is_low:
            self.status.setStyleSheet(f"color: {theme.WARN}; font-weight: 600;")
        else:
            self.status.setStyleSheet("")

    def _table_widget(self, grid) -> QTableWidget:
        tw = QTableWidget(grid.rows, grid.cols)
        tw.horizontalHeader().setVisible(False)
        tw.verticalHeader().setVisible(False)
        tw.setLayoutDirection(
            Qt.LayoutDirection.RightToLeft if is_rtl(self.block.text) else Qt.LayoutDirection.LeftToRight
        )
        tw.setEditTriggers(
            QAbstractItemView.EditTrigger.DoubleClicked | QAbstractItemView.EditTrigger.EditKeyPressed
        )
        for c in grid.cells:
            item = QTableWidgetItem(c.text)
            if c.header:
                f = item.font()
                f.setBold(True)
                item.setFont(f)
            tw.setItem(c.row, c.col, item)
            if c.rowspan > 1 or c.colspan > 1:
                tw.setSpan(c.row, c.col, c.rowspan, c.colspan)
        tw.setWordWrap(True)
        tw.resizeColumnsToContents()
        for k in range(grid.cols):  # long cells wrap instead of pushing the other columns out of sight
            tw.setColumnWidth(k, min(tw.columnWidth(k), MAX_COL_WIDTH))
        tw.resizeRowsToContents()
        height = sum(tw.rowHeight(r) for r in range(grid.rows)) + 6
        tw.setFixedHeight(min(height, 700))
        tw.itemChanged.connect(lambda item, g=grid: self._cell_edited(g, item))
        tw.cellClicked.connect(lambda *_: self.clicked.emit(self.index))
        tw.cellClicked.connect(
            lambda r, c, g=grid: self.cell_clicked.emit(self.index, self.grids.index(g), r, c)
        )
        return tw

    def _text_edited(self, text: str) -> None:
        self.block.html = html_lib.escape(text).replace("\n", "<br/>")
        self.block.edited = True
        self._update_status(self.low_conf)
        self.changed.emit(self.index)

    def _cell_edited(self, grid, item: QTableWidgetItem) -> None:
        found = False
        for c in grid.cells:
            if c.row == item.row() and c.col == item.column():
                c.text = item.text()
                found = True
                break
        if not found:
            grid.cells.append(Cell(item.text(), item.row(), item.column()))
        self.block.html = "".join(grid_to_html(g) for g in self.grids)
        self.block.edited = True
        self._update_status(self.low_conf)
        self.changed.emit(self.index)

    def eventFilter(self, obj, event) -> bool:
        if event.type() == event.Type.FocusIn:
            self.clicked.emit(self.index)
        return False

    def mousePressEvent(self, e) -> None:
        self.clicked.emit(self.index)
        super().mousePressEvent(e)

    def set_selected(self, on: bool) -> None:
        self.setProperty("selected", "true" if on else "false")
        self.style().unpolish(self)
        self.style().polish(self)


class BlocksPanel(QScrollArea):
    block_clicked = Signal(int)
    block_changed = Signal(int)
    save_table = Signal(int, str)  # block index, format
    cell_clicked = Signal(int, int, int, int)  # block, table number, row, column
    block_relabeled = Signal(int, str)
    block_deleted = Signal(int)
    block_merged = Signal(int)
    block_added = Signal()

    def __init__(self):
        super().__init__()
        self.setObjectName("blocks_scroll")
        self.setWidgetResizable(True)
        self.cards: list[BlockCard] = []
        self._empty()

    def _empty(self, message: str = "") -> None:
        w = QWidget()
        lay = QVBoxLayout(w)
        if message:
            lbl = QLabel(message)
            lbl.setObjectName("muted")
            lbl.setWordWrap(True)
            lay.addWidget(lbl)
        lay.addStretch(1)
        self.setWidget(w)
        self.cards = []

    def show_page(self, page: Page | None, low_conf: float) -> None:
        if page is None:
            return self._empty()
        if page.status == "error":
            return self._empty(t("page_error", e=page.error))
        if page.status != "done":
            return self._empty(t("not_read"))
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setSpacing(10)
        self.cards = []
        for i, b in enumerate(page.blocks):
            can_merge = (
                i + 1 < len(page.blocks)
                and not b.is_table
                and b.label != "picture"
                and not page.blocks[i + 1].is_table
                and page.blocks[i + 1].label != "picture"
            )
            card = BlockCard(i, b, low_conf, can_merge=can_merge)
            card.clicked.connect(self.block_clicked.emit)
            card.changed.connect(self.block_changed.emit)
            card.save_table.connect(self.save_table.emit)
            card.cell_clicked.connect(self.cell_clicked.emit)
            card.relabeled.connect(self.block_relabeled.emit)
            card.deleted.connect(self.block_deleted.emit)
            card.merged.connect(self.block_merged.emit)
            lay.addWidget(card)
            self.cards.append(card)
        add_btn = QPushButton(" " + t("add_block").lstrip("+ "), objectName="tool")
        add_btn.setIcon(theme.icon("plus", theme.MUTED, 16))
        add_btn.setIconSize(QSize(16, 16))
        add_btn.clicked.connect(lambda: self.block_added.emit())
        lay.addWidget(add_btn)
        lay.addStretch(1)
        self.setWidget(w)

    def select(self, index: int) -> None:
        for c in self.cards:
            c.set_selected(c.index == index)
        if 0 <= index < len(self.cards):
            self.ensureWidgetVisible(self.cards[index], 0, 40)
