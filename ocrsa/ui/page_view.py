"""The page image with a coloured box per block. Click a box to jump to its text; Ctrl+wheel zooms.

`focus(rect)` puts a bright, briefly pulsing box on one exact place (a table cell or row, a search hit),
so the eye finds it at once."""

from __future__ import annotations

from PySide6.QtCore import QRectF, Qt, QTimer, QVariantAnimation, Signal
from PySide6.QtGui import QBrush, QColor, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QGraphicsPixmapItem, QGraphicsRectItem, QGraphicsScene, QGraphicsView

from ..document import Page
from . import theme


class BlockItem(QGraphicsRectItem):
    def __init__(self, index: int, rect: QRectF, label: str, low: bool, view: PageView):
        super().__init__(rect)
        self.index, self.label, self.low, self.view = index, label, low, view
        self.setAcceptHoverEvents(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.set_selected(False)

    def set_selected(self, on: bool) -> None:
        color = theme.block_color(self.label)
        width = 4 if on else 2
        pen = QPen(theme.block_color(self.label) if not self.low else theme.qcolor_warn(), width)
        if self.low and not on:
            pen.setStyle(Qt.PenStyle.DashLine)
        pen.setCosmetic(True)
        self.setPen(pen)
        fill = color
        fill.setAlphaF(0.22 if on else 0.08)
        self.setBrush(QBrush(fill))

    def hoverEnterEvent(self, e) -> None:
        fill = theme.block_color(self.label, 0.18)
        self.setBrush(QBrush(fill))

    def hoverLeaveEvent(self, e) -> None:
        self.set_selected(self.index == self.view.selected)

    def mousePressEvent(self, e) -> None:
        self.view.select(self.index)
        self.view.block_clicked.emit(self.index)


class PageView(QGraphicsView):
    block_clicked = Signal(int)
    region_selected = Signal(object)  # (x0, y0, x1, y1) in page-image pixels
    zoom_changed = Signal(int)  # rounded zoom percentage (e.g. 72)

    def __init__(self):
        super().__init__()
        self.setScene(QGraphicsScene(self))
        self.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.items_by_index: dict[int, BlockItem] = {}
        self.selected = -1
        self._fit_mode: str = "page"  # "page" | "width" | "manual"
        self._show_boxes = True
        self._focus: QGraphicsRectItem | None = None
        self._pulse = QVariantAnimation(self, startValue=0.0, endValue=1.0, duration=1400)
        self._pulse.valueChanged.connect(self._pulse_step)
        self._crop_mode = False
        self._crop_origin = None
        self._crop_rect_item: QGraphicsRectItem | None = None

    def boxes_visible(self) -> bool:
        return self._show_boxes

    def set_boxes_visible(self, visible: bool) -> None:
        self._show_boxes = bool(visible)
        for item in self.items_by_index.values():
            item.setVisible(self._show_boxes)

    def zoom_percent(self) -> int:
        return max(1, round(self.transform().m11() * 100))

    def _emit_zoom(self) -> None:
        self.zoom_changed.emit(self.zoom_percent())

    def set_crop_mode(self, enabled: bool) -> None:
        self._crop_mode = bool(enabled)
        self._crop_origin = None
        if self._crop_rect_item is not None:
            self.scene().removeItem(self._crop_rect_item)
            self._crop_rect_item = None
        if self._crop_mode:
            self.setDragMode(QGraphicsView.DragMode.NoDrag)
            self.viewport().setCursor(Qt.CursorShape.CrossCursor)
        else:
            self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
            self.viewport().unsetCursor()

    def mousePressEvent(self, e) -> None:
        if self._crop_mode and e.button() == Qt.MouseButton.LeftButton:
            pos = self.mapToScene(e.position().toPoint())
            self._crop_origin = pos
            if self._crop_rect_item is not None:
                self.scene().removeItem(self._crop_rect_item)
            pen = QPen(QColor(theme.ACCENT), 2, Qt.PenStyle.DashLine)
            pen.setCosmetic(True)
            fill = QColor(theme.ACCENT)
            fill.setAlphaF(0.18)
            self._crop_rect_item = self.scene().addRect(QRectF(pos, pos), pen, QBrush(fill))
            self._crop_rect_item.setZValue(20)
            e.accept()
            return
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e) -> None:
        if self._crop_mode and self._crop_origin is not None and self._crop_rect_item is not None:
            pos = self.mapToScene(e.position().toPoint())
            rect = QRectF(self._crop_origin, pos).normalized() & self.scene().sceneRect()
            self._crop_rect_item.setRect(rect)
            e.accept()
            return
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e) -> None:
        if self._crop_mode and self._crop_origin is not None and self._crop_rect_item is not None:
            rect = self._crop_rect_item.rect().normalized() & self.scene().sceneRect()
            self.set_crop_mode(False)
            if rect.width() >= 12 and rect.height() >= 12:
                self.region_selected.emit((rect.left(), rect.top(), rect.right(), rect.bottom()))
            e.accept()
            return
        super().mouseReleaseEvent(e)

    def show_page(self, image_path: str | None, page: Page | None, low_conf: float) -> None:
        scene = self.scene()
        self._pulse.stop()
        self._focus = None  # scene.clear() deletes it
        self._crop_rect_item = None
        self._crop_origin = None
        scene.clear()
        self.items_by_index.clear()
        self.selected = -1
        if not image_path or page is None:
            return
        pix = QPixmap(image_path)
        rect_scene = QRectF(pix.rect())
        # Subtle elevated paper drop shadow & hairline border for both dark and light canvases.
        shadow_pen = QPen(Qt.PenStyle.NoPen)
        shadow = scene.addRect(
            rect_scene.adjusted(4, 6, 8, 10),
            shadow_pen,
            QBrush(QColor(0, 0, 0, 52 if theme.current_theme() == "dark" else 22)),
        )
        shadow.setZValue(-2)
        bg = scene.addRect(
            rect_scene,
            QPen(QColor(theme.LINE), 1),
            QBrush(QColor("#ffffff")),
        )
        bg.setZValue(-1)
        scene.addItem(QGraphicsPixmapItem(pix))
        scene.setSceneRect(rect_scene.adjusted(-12, -12, 16, 18))
        sx = pix.width() / page.width if page.width else 1
        sy = pix.height() / page.height if page.height else 1
        for i, b in enumerate(page.blocks):
            x0, y0, x1, y1 = b.bbox
            rect = QRectF(x0 * sx, y0 * sy, max(1, (x1 - x0) * sx), max(1, (y1 - y0) * sy))
            low = (
                b.confidence is not None and b.confidence < low_conf and not b.edited and b.label != "picture"
            )
            item = BlockItem(i, rect, b.label, low, self)
            item.setVisible(self._show_boxes)
            scene.addItem(item)
            self.items_by_index[i] = item
        self._fit_mode = "page"
        self.fit_page()
        QTimer.singleShot(0, self, lambda: self.fit_page() if self._fit_mode == "page" else None)

    def select(self, index: int) -> None:
        if self.selected in self.items_by_index:
            self.items_by_index[self.selected].set_selected(False)
        self.selected = index
        if index in self.items_by_index:
            item = self.items_by_index[index]
            item.set_selected(True)
            self.ensureVisible(item, 40, 40)

    def focus(self, rect: QRectF) -> None:
        """Highlight one exact place (scene = image pixels) and scroll it into view."""
        self.clear_focus()
        item = QGraphicsRectItem(rect.adjusted(-3, -3, 3, 3))
        pen = QPen(QColor(theme.ACCENT), 3)
        pen.setCosmetic(True)
        item.setPen(pen)
        item.setZValue(10)
        item.setAcceptedMouseButtons(Qt.MouseButton.NoButton)  # clicks go to the block box underneath
        self.scene().addItem(item)
        self._focus = item
        self.ensureVisible(item, 60, 80)
        self._pulse.stop()
        self._pulse.start()

    def clear_focus(self) -> None:
        self._pulse.stop()
        if self._focus is not None:
            self.scene().removeItem(self._focus)
            self._focus = None

    def _pulse_step(self, t: float) -> None:
        if self._focus is None:
            return
        # Two soft flashes, then a light steady fill that stays until the next selection.
        import math

        alpha = 0.12 + 0.33 * abs(math.sin(t * 2 * math.pi)) * (1 - t)
        color = QColor(theme.ACCENT)
        color.setAlphaF(max(0.12, alpha))
        self._focus.setBrush(QBrush(color))

    def zoom(self, factor: float) -> None:
        self._fit_mode = "manual"
        self.scale(factor, factor)
        self._emit_zoom()

    def fit_page(self, reset: bool = False) -> None:
        if reset:
            self._fit_mode = "page"
        rect = self.scene().sceneRect()
        vp_w = self.viewport().width()
        vp_h = self.viewport().height()
        if rect.width() <= 0 or rect.height() <= 0 or vp_w <= 20 or vp_h <= 20:
            return
        self.resetTransform()
        scale = max(0.05, min((vp_w - 20) / rect.width(), (vp_h - 20) / rect.height()))
        self.scale(scale, scale)
        self.centerOn(rect.center())
        self._emit_zoom()

    def fit_width(self, reset: bool = False) -> None:
        if reset:
            self._fit_mode = "width"
        rect = self.scene().sceneRect()
        if rect.width() <= 0:
            return
        self.resetTransform()
        scale = max(0.05, (self.viewport().width() - 24) / rect.width())
        self.scale(scale, scale)
        self._emit_zoom()

    def resizeEvent(self, e) -> None:
        super().resizeEvent(e)
        if self._fit_mode == "page":
            self.fit_page()
        elif self._fit_mode == "width":
            self.fit_width()

    def wheelEvent(self, e) -> None:
        if e.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self._fit_mode = "manual"
            factor = 1.15 if e.angleDelta().y() > 0 else 1 / 1.15
            self.scale(factor, factor)
            self._emit_zoom()
        else:
            super().wheelEvent(e)
