"""Colours, fonts and stylesheets. Dark and Light themes, one accent (teal), block colours by type."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QByteArray, QPointF, QRect, QRectF, QSize, Qt
from PySide6.QtGui import (
    QColor,
    QGuiApplication,
    QIcon,
    QIconEngine,
    QLinearGradient,
    QPainter,
    QPalette,
    QPen,
    QPixmap,
)
from PySide6.QtSvg import QSvgRenderer

ICONS_DIR = Path(__file__).resolve().parent / "icons"
_CHECK_ICON = (ICONS_DIR / "check.svg").as_posix()
_RADIO_ICON = (ICONS_DIR / "radio.svg").as_posix()


_SVG_TEXT_CACHE: dict[str, str] = {}
_ICON_CACHE: dict[tuple[str, str, int], QIcon] = {}
_PIXMAP_CACHE: dict[tuple[str, str, int, int, int], QPixmap] = {}


def _tinted_svg_bytes(name: str, color: str) -> QByteArray | None:
    raw = _SVG_TEXT_CACHE.get(name)
    if raw is None:
        path = ICONS_DIR / f"{name}.svg"
        if not path.exists():
            return None
        raw = path.read_text(encoding="utf-8")
        _SVG_TEXT_CACHE[name] = raw
    tinted = raw.replace("#ffffff", color).replace("currentColor", color)
    return QByteArray(tinted.encode("utf-8"))


def _render_svg_pixmap(name: str, color: str, w: int, h: int, dpr: float) -> QPixmap:
    dpr_val = max(1.0, float(dpr))
    dpr_key = round(dpr_val * 100)
    w = max(1, int(w))
    h = max(1, int(h))
    ckey = (name, color, w, h, dpr_key)
    cached = _PIXMAP_CACHE.get(ckey)
    if cached is not None:
        return cached
    data = _tinted_svg_bytes(name, color)
    if data is None:
        return QPixmap()
    renderer = QSvgRenderer(data)
    if not renderer.isValid():
        return QPixmap()
    pw = max(1, round(w * dpr_val))
    ph = max(1, round(h * dpr_val))
    pm = QPixmap(pw, ph)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    renderer.render(p, QRectF(0, 0, pw, ph))
    p.end()
    pm.setDevicePixelRatio(dpr_val)
    _PIXMAP_CACHE[ckey] = pm
    return pm


class _SvgIconEngine(QIconEngine):
    """Vector SVG icon engine that renders at exact logical size on every DPI (1x, 1.25x, 1.5x, 2x+)."""

    def __init__(self, name: str, color: str, default_size: int):
        super().__init__()
        self._name = name
        self._color = color
        self._default_size = default_size

    def _effective_color(self, mode: QIcon.Mode) -> str:
        return MUTED if mode == QIcon.Mode.Disabled else self._color

    def actualSize(self, size: QSize, mode: QIcon.Mode, state: QIcon.State) -> QSize:
        if not size.isValid() or size.width() <= 0 or size.height() <= 0:
            return QSize(self._default_size, self._default_size)
        return size

    def availableSizes(self, mode: QIcon.Mode, state: QIcon.State) -> list[QSize]:
        s = self._default_size
        return [QSize(s, s)]

    def scaledPixmap(self, size: QSize, mode: QIcon.Mode, state: QIcon.State, scale: float) -> QPixmap:
        w = size.width() if size.width() > 0 else self._default_size
        h = size.height() if size.height() > 0 else self._default_size
        return _render_svg_pixmap(self._name, self._effective_color(mode), w, h, max(1.0, scale))

    def pixmap(self, size: QSize, mode: QIcon.Mode, state: QIcon.State) -> QPixmap:
        screen = QGuiApplication.primaryScreen()
        dpr = screen.devicePixelRatio() if screen is not None else 1.0
        return self.scaledPixmap(size, mode, state, dpr)

    def paint(self, painter: QPainter, rect: QRect, mode: QIcon.Mode, state: QIcon.State) -> None:
        if rect.isEmpty():
            return
        data = _tinted_svg_bytes(self._name, self._effective_color(mode))
        if data is None:
            return
        renderer = QSvgRenderer(data)
        if not renderer.isValid():
            return
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        if mode == QIcon.Mode.Disabled:
            painter.setOpacity(0.45)
        renderer.render(
            painter, QRectF(QPointF(rect.x(), rect.y()), QSize(rect.width(), rect.height()).toSizeF())
        )
        painter.restore()

    def clone(self) -> QIconEngine:
        return _SvgIconEngine(self._name, self._color, self._default_size)


def icon(name: str, color: str | None = None, size: int = 20) -> QIcon:
    """Return a crisp, DPI-exact tinted Lucide SVG icon from ocrsa/ui/icons/."""
    col = color or TEXT
    key = (name, col, size)
    cached = _ICON_CACHE.get(key)
    if cached is not None:
        return cached
    path = ICONS_DIR / f"{name}.svg"
    if not path.exists():
        return QIcon()
    out = QIcon(_SvgIconEngine(name, col, size))
    _ICON_CACHE[key] = out
    return out


def make_app_icon() -> QIcon:
    """Crisp rounded-teal document mark icon for the window and taskbar."""
    pm = QPixmap(64, 64)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    grad = QLinearGradient(4, 4, 60, 60)
    grad.setColorAt(0, QColor("#14b8a6"))
    grad.setColorAt(1, QColor("#0d9488"))
    p.setBrush(grad)
    p.setPen(Qt.PenStyle.NoPen)
    p.drawRoundedRect(QRectF(4, 4, 56, 56), 15, 15)
    pen = QPen(QColor("#ffffff"), 4.6)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    p.drawLine(19, 21, 45, 21)
    p.drawLine(19, 32, 39, 32)
    p.drawLine(19, 43, 31, 43)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#ffffff"))
    p.drawEllipse(QRectF(39, 38, 9, 9))
    p.end()
    return QIcon(pm)


THEMES: dict[str, dict[str, str]] = {
    "dark": {
        "BG": "#0f1113",
        "SURFACE": "#16191c",
        "SURFACE_2": "#1d2125",
        "SURFACE_3": "#262b30",
        "LINE": "#2e343a",
        "TEXT": "#e9ecef",
        "MUTED": "#8b939b",
        "ACCENT": "#2bb3a3",
        "ACCENT_INK": "#06201d",
        "WARN": "#e8a33d",
        "ERR": "#e5616a",
        "OK": "#5cc489",
    },
    "light": {
        "BG": "#f3f5f7",
        "SURFACE": "#ffffff",
        "SURFACE_2": "#eef1f5",
        "SURFACE_3": "#e2e7ee",
        "LINE": "#cfd7e1",
        "TEXT": "#182026",
        "MUTED": "#5c6873",
        "ACCENT": "#0f8a7d",
        "ACCENT_INK": "#ffffff",
        "WARN": "#c27803",
        "ERR": "#c93b44",
        "OK": "#1e8e5a",
    },
}

FONT = "Segoe UI"  # covers Arabic and Latin on Windows

BLOCK_COLORS = {
    "title": "#e5616a", "section_header": "#e98a5b", "text": "#4aa3df", "list": "#7f8cf0",
    "table": "#e8a33d", "caption": "#b07fe0", "footnote": "#8b939b", "page_header": "#c084fc",
    "page_footer": "#c084fc", "page_number": "#c084fc", "formula": "#5cc489", "picture": "#6b7280",
    "seal": "#f472b6", "form": "#2bb3a3", "other": "#8b939b",
}  # fmt: skip

_CURRENT = "dark"

# Module-level constants kept in sync by set_theme() so existing references like theme.MUTED stay live.
BG = THEMES["dark"]["BG"]
SURFACE = THEMES["dark"]["SURFACE"]
SURFACE_2 = THEMES["dark"]["SURFACE_2"]
SURFACE_3 = THEMES["dark"]["SURFACE_3"]
LINE = THEMES["dark"]["LINE"]
TEXT = THEMES["dark"]["TEXT"]
MUTED = THEMES["dark"]["MUTED"]
ACCENT = THEMES["dark"]["ACCENT"]
ACCENT_INK = THEMES["dark"]["ACCENT_INK"]
WARN = THEMES["dark"]["WARN"]
ERR = THEMES["dark"]["ERR"]
OK = THEMES["dark"]["OK"]


def current_theme() -> str:
    return _CURRENT


def build_stylesheet(name: str = "dark") -> str:
    p = THEMES["light" if name == "light" else "dark"]
    return f"""
* {{ font-family: "{FONT}"; font-size: 10pt; color: {p["TEXT"]}; }}
QMainWindow, QWidget#root {{ background: {p["BG"]}; }}
QWidget#topbar {{ background: {p["SURFACE"]}; border-bottom: 1px solid {p["LINE"]}; }}
QWidget#findbar {{ background: {p["SURFACE_2"]}; border: 1px solid {p["LINE"]}; border-radius: 6px; }}
QWidget#cropbar {{ background: rgba(43,179,163,0.14); border: 1px solid {p["ACCENT"]}; border-radius: 6px; }}
QFrame#vsep {{ background: {p["LINE"]}; max-width: 1px; min-width: 1px; border: none; }}
QFrame#hsep {{ background: {p["LINE"]}; max-height: 1px; min-height: 1px; border: none; }}
QFrame#pill_group {{ background: {p["SURFACE_2"]}; border: 1px solid {p["LINE"]}; border-radius: 7px; }}
QLabel#warn_badge {{
    background: rgba(232,163,61,0.16); color: {p["WARN"]}; border: 1px solid rgba(232,163,61,0.4);
    border-radius: 999px; padding: 2px 9px; font-size: 9pt; font-weight: 600;
}}
QListWidget, QScrollArea, QGraphicsView, QPlainTextEdit, QTableWidget {{
    background: {p["SURFACE"]}; border: 1px solid {p["LINE"]}; border-radius: 8px;
}}
QGraphicsView {{ border: none; background: {p["BG"]}; }}
QScrollArea#blocks_scroll {{ border: none; background: {p["SURFACE"]}; }}
QPlainTextEdit#block_edit {{
    background: transparent; border: none; border-radius: 0; padding: 2px 0; font-size: 11pt;
}}
QListWidget::item:selected {{ background: {p["SURFACE_3"]}; color: {p["TEXT"]}; border: 1px solid {p["ACCENT"]}; border-radius: 6px; }}
QPushButton {{
    background: {p["SURFACE_2"]}; border: 1px solid {p["LINE"]}; border-radius: 8px; padding: 7px 14px;
}}
QPushButton:hover {{ background: {p["SURFACE_3"]}; }}
QPushButton:disabled {{ color: {p["MUTED"]}; }}
QPushButton#primary {{ background: {p["ACCENT"]}; color: {p["ACCENT_INK"]}; border: none; font-weight: 600; }}
QPushButton#primary:hover {{ background: {p["ACCENT"]}; opacity: 0.92; }}
QPushButton#primary:disabled {{ background: {p["SURFACE_3"]}; color: {p["MUTED"]}; }}
QComboBox {{ background: {p["SURFACE_2"]}; border: 1px solid {p["LINE"]}; border-radius: 8px; padding: 5px 10px; }}
QComboBox QAbstractItemView {{ background: {p["SURFACE_2"]}; selection-background-color: {p["SURFACE_3"]}; }}
QProgressBar {{ background: {p["SURFACE_2"]}; border: 1px solid {p["LINE"]}; border-radius: 4px; height: 8px; }}
QProgressBar::chunk {{ background: {p["ACCENT"]}; border-radius: 4px; }}
QLabel#muted {{ color: {p["MUTED"]}; }}
QLabel#heading {{ font-size: 14pt; font-weight: 600; }}
QLineEdit {{ background: {p["SURFACE_2"]}; border: 1px solid {p["LINE"]}; border-radius: 8px; padding: 7px 12px; font-size: 10.5pt; }}
QLineEdit:focus {{ border: 1px solid {p["ACCENT"]}; }}
QListWidget::item {{ padding: 6px; }}
QPushButton#tool {{ padding: 5px 11px; min-width: 24px; }}
QPushButton#tool:checked {{ background: {p["ACCENT"]}; color: {p["ACCENT_INK"]}; border-color: {p["ACCENT"]}; }}
QPushButton#tool::menu-indicator {{ image: none; width: 0px; }}
QPushButton#icon_btn {{
    background: transparent; border: none; border-radius: 7px; padding: 5px 7px; min-width: 30px; min-height: 28px;
}}
QPushButton#icon_btn:hover {{ background: {p["SURFACE_3"]}; }}
QPushButton#icon_btn:checked {{ background: rgba(43,179,163,0.18); border: 1px solid rgba(43,179,163,0.45); }}
QPushButton#icon_btn:disabled {{ color: {p["MUTED"]}; }}
QPushButton#icon_btn::menu-indicator {{ image: none; width: 0px; }}
QPushButton#zoom_readout {{
    background: transparent; border: none; border-radius: 6px; padding: 4px 8px;
    font-size: 9.5pt; font-weight: 600; color: {p["TEXT"]}; min-width: 48px;
}}
QPushButton#zoom_readout:hover {{ background: {p["SURFACE_3"]}; }}
QScrollBar:vertical {{ background: transparent; width: 9px; margin: 2px 0; }}
QScrollBar:horizontal {{ background: transparent; height: 9px; margin: 0 2px; }}
QScrollBar::handle {{ background: {p["SURFACE_3"]}; border-radius: 4px; min-height: 28px; min-width: 28px; }}
QScrollBar::handle:hover {{ background: {p["LINE"]}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: none; }}
QAbstractScrollArea::corner {{ background: transparent; }}
QLabel#hint {{ color: {p["MUTED"]}; font-size: 12pt; }}
QFrame#card {{ background: {p["SURFACE_2"]}; border: 1px solid {p["LINE"]}; border-radius: 10px; }}
QFrame#card:hover {{ border: 1px solid {p["MUTED"]}; }}
QFrame#card[selected="true"] {{ border: 1.5px solid {p["ACCENT"]}; background: {p["SURFACE_3"]}; }}
QLabel#chip, QPushButton#chip {{ border-radius: 6px; padding: 2px 8px; font-size: 9pt; border: none; }}
QPushButton#chip::menu-indicator {{ image: none; width: 0px; }}
QPlainTextEdit {{ font-size: 11pt; padding: 4px; }}
QHeaderView::section {{ background: {p["SURFACE_3"]}; border: none; padding: 4px; }}
QStatusBar {{ background: {p["SURFACE"]}; color: {p["MUTED"]}; }}
QSplitter::handle {{ background: {p["BG"]}; }}
QCheckBox::indicator, QRadioButton::indicator {{ width: 17px; height: 17px; border: 1.5px solid {p["MUTED"]};
    background: {p["SURFACE_2"]}; }}
QCheckBox::indicator {{ border-radius: 4px; }}
QRadioButton::indicator {{ border-radius: 9px; }}
QCheckBox::indicator:checked, QRadioButton::indicator:checked {{ background: {p["ACCENT"]}; border: 1.5px solid {p["ACCENT"]}; }}
QCheckBox::indicator:checked {{ image: url("{_CHECK_ICON}"); }}
QRadioButton::indicator:checked {{ image: url("{_RADIO_ICON}"); }}
QCheckBox::indicator:disabled, QRadioButton::indicator:disabled {{ border: 1px solid {p["LINE"]}; }}
QCheckBox, QRadioButton {{ spacing: 8px; }}
QListView::indicator {{ width: 17px; height: 17px; border: 1.5px solid {p["MUTED"]}; border-radius: 4px;
    background: {p["SURFACE_2"]}; }}
QListView::indicator:checked {{ background: {p["ACCENT"]}; border: 1.5px solid {p["ACCENT"]}; image: url("{_CHECK_ICON}"); }}
QMenu {{ background: {p["SURFACE_2"]}; border: 1px solid {p["LINE"]}; border-radius: 10px; padding: 6px; }}
QMenu::item {{ padding: 7px 16px; border-radius: 6px; }}
QMenu::item:selected {{ background: {p["SURFACE_3"]}; }}
QMenu::separator {{ height: 1px; background: {p["LINE"]}; margin: 4px 8px; }}
QToolTip {{ background: {p["SURFACE_3"]}; color: {p["TEXT"]}; border: 1px solid {p["LINE"]}; border-radius: 6px; padding: 5px 8px; }}
QDialog {{ background: {p["BG"]}; }}
QGroupBox {{
    background: {p["SURFACE"]}; border: 1px solid {p["LINE"]}; border-radius: 12px;
    margin-top: 14px; padding: 14px 14px 12px 14px; font-weight: 600;
}}
QGroupBox::title {{ subcontrol-origin: margin; subcontrol-position: top right; padding: 0 8px; color: {p["MUTED"]}; font-size: 9.5pt; }}
QGroupBox:disabled QLabel, QGroupBox:disabled QLineEdit, QGroupBox:disabled QComboBox {{ color: {p["MUTED"]}; }}
QSpinBox, QDoubleSpinBox {{ background: {p["SURFACE_2"]}; border: 1px solid {p["LINE"]}; border-radius: 7px; padding: 5px 9px; }}
QAbstractSpinBox::up-button, QAbstractSpinBox::down-button {{ subcontrol-origin: border; width: 0px; height: 0px;
    border: none; }}
QTextBrowser {{ background: {p["SURFACE"]}; border: 1px solid {p["LINE"]}; border-radius: 10px; padding: 12px; font-size: 11.5pt; }}
QTabWidget::pane {{ border: none; }}
QTabBar::tab {{ background: {p["SURFACE_2"]}; border: 1px solid {p["LINE"]}; padding: 7px 16px; margin: 0 2px;
    border-top-left-radius: 6px; border-top-right-radius: 6px; font-size: 11pt; }}
QWidget#sidebar {{ background: {p["SURFACE"]}; border: none; }}
QWidget#sidebar[dir="rtl"] QPushButton#nav,
QWidget#sidebar[dir="rtl"] QPushButton#sidebar_foot,
QWidget#sidebar[dir="rtl"] QPushButton#folder_btn {{ text-align: right; }}
QWidget#sidebar[dir="ltr"] QPushButton#nav,
QWidget#sidebar[dir="ltr"] QPushButton#sidebar_foot,
QWidget#sidebar[dir="ltr"] QPushButton#folder_btn {{ text-align: left; }}
QPushButton#nav {{
    background: transparent; border: none; border-radius: 9px; padding: 9px 12px; color: {p["MUTED"]}; font-weight: 500;
}}
QPushButton#nav:hover {{ background: {p["SURFACE_2"]}; color: {p["TEXT"]}; }}
QPushButton#nav:checked {{ background: rgba(43,179,163,0.14); color: {p["ACCENT"]}; font-weight: 600; }}
QPushButton#folder_btn {{
    background: transparent; border: none; border-radius: 8px; padding: 8px 12px; color: {p["TEXT"]}; font-weight: 400;
}}
QPushButton#folder_btn:hover {{ background: {p["SURFACE_2"]}; }}
QPushButton#folder_btn:checked {{ background: {p["SURFACE_3"]}; color: {p["TEXT"]}; font-weight: 600; }}
QScrollArea#folders_scroll, QWidget#folders_body {{ border: none; background: transparent; }}
QPushButton#sidebar_foot {{
    background: transparent; border: none; border-radius: 8px; padding: 8px 10px; color: {p["MUTED"]}; font-weight: 500;
}}
QPushButton#sidebar_foot:hover {{ background: {p["SURFACE_2"]}; color: {p["TEXT"]}; }}
QScrollArea#docs_scroll, QWidget#docs_canvas {{ border: none; background: {p["BG"]}; }}
QFrame#doc_card {{
    background: {p["SURFACE"]}; border: 1px solid {p["LINE"]}; border-radius: 14px;
}}
QFrame#doc_card:hover {{
    border: 1.5px solid {p["ACCENT"]}; background: {p["SURFACE_2"]};
}}
QFrame#doc_card[ticked="true"] {{
    border: 2px solid {p["ACCENT"]}; background: {p["SURFACE_2"]};
}}
QFrame#doc_cover {{
    background: {p["SURFACE_2"]}; border: 1px solid {p["LINE"]}; border-radius: 9px;
}}
QLabel#doc_title {{
    font-size: 9.5pt; font-weight: 600; color: {p["TEXT"]}; background: transparent; border: none;
}}
QLabel#status_pill_done {{
    background: rgba(92,196,137,0.16); color: {p["OK"]}; border: 1px solid rgba(92,196,137,0.38);
    border-radius: 999px; padding: 2px 9px; font-size: 8.5pt; font-weight: 600;
}}
QLabel#status_pill_unread {{
    background: rgba(232,163,61,0.16); color: {p["WARN"]}; border: 1px solid rgba(232,163,61,0.40);
    border-radius: 999px; padding: 2px 9px; font-size: 8.5pt; font-weight: 600;
}}
QScrollArea#settings_scroll, QWidget#settings_body {{ border: none; background: {p["BG"]}; }}
QTabBar::tab:selected {{ background: {p["SURFACE_3"]}; border-bottom: 2px solid {p["ACCENT"]}; font-weight: 600; }}
QFrame#pill_group {{ background: {p["SURFACE_2"]}; border: 1px solid {p["LINE"]}; border-radius: 9px; }}
QLabel#warn_badge {{
    background: rgba(232,163,61,0.16); color: {p["WARN"]}; border: 1px solid rgba(232,163,61,0.4);
    border-radius: 999px; padding: 3px 10px; font-size: 9pt; font-weight: 600;
}}
QListWidget#thumbs_strip {{
    background: {p["SURFACE"]}; border: 1px solid {p["LINE"]}; border-radius: 10px; padding: 4px;
}}
QListWidget#thumbs_strip::item {{
    border-radius: 8px; padding: 6px 4px; margin: 2px 0;
}}
QListWidget#thumbs_strip::item:selected {{
    background: rgba(43,179,163,0.14); border: 1.5px solid {p["ACCENT"]};
}}
"""


STYLESHEET = build_stylesheet("dark")


def set_theme(name: str) -> str:
    """Switch active theme constants and return its generated stylesheet."""
    global _CURRENT, BG, SURFACE, SURFACE_2, SURFACE_3, LINE, TEXT, MUTED, ACCENT, ACCENT_INK, WARN, ERR, OK
    global STYLESHEET

    _CURRENT = "light" if name == "light" else "dark"
    p = THEMES[_CURRENT]
    BG = p["BG"]
    SURFACE = p["SURFACE"]
    SURFACE_2 = p["SURFACE_2"]
    SURFACE_3 = p["SURFACE_3"]
    LINE = p["LINE"]
    TEXT = p["TEXT"]
    MUTED = p["MUTED"]
    ACCENT = p["ACCENT"]
    ACCENT_INK = p["ACCENT_INK"]
    WARN = p["WARN"]
    ERR = p["ERR"]
    OK = p["OK"]
    STYLESHEET = build_stylesheet(_CURRENT)
    return STYLESHEET


def qcolor_warn() -> QColor:
    return QColor(WARN)


def apply_palette() -> None:
    """Palette colours the stylesheet can't set: links, highlights, and text defaults."""
    p = THEMES[_CURRENT]
    pal = QGuiApplication.palette()
    pal.setColor(QPalette.ColorRole.WindowText, QColor(p["TEXT"]))
    pal.setColor(QPalette.ColorRole.Text, QColor(p["TEXT"]))
    pal.setColor(QPalette.ColorRole.ButtonText, QColor(p["TEXT"]))
    pal.setColor(QPalette.ColorRole.Highlight, QColor(p["SURFACE_3"]))
    pal.setColor(QPalette.ColorRole.HighlightedText, QColor(p["TEXT"]))
    pal.setColor(QPalette.ColorRole.Link, QColor(ACCENT))
    pal.setColor(QPalette.ColorRole.LinkVisited, QColor(ACCENT))
    QGuiApplication.setPalette(pal)


def apply_theme(app, name: str) -> None:
    """Apply a theme stylesheet and palette to a live QApplication."""
    ss = set_theme(name)
    app.setStyleSheet(ss)
    apply_palette()


def block_color(label: str, alpha: float = 1.0) -> QColor:
    c = QColor(BLOCK_COLORS.get(label, "#8b939b"))
    c.setAlphaF(alpha)
    return c
