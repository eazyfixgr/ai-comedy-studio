"""Pixel-accurate image viewing with normalized, synchronizable navigation."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QImage, QImageReader, QPainter, QPixmap, QTransform
from PySide6.QtWidgets import QGraphicsScene, QGraphicsView


class ImageView(QGraphicsView):
    navigation_changed = Signal(float, object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setScene(QGraphicsScene(self))
        self.setBackgroundBrush(QColor("#0b1018"))
        self.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.NoAnchor)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.NoAnchor)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setMinimumSize(160, 180)
        self.image = QImage()
        self.image_item = None
        self._zoom = 1.0
        self._center = QPointF(0.5, 0.5)
        self._panning = False
        self._updating = False
        self._empty = self.scene().addText("Επίλεξε εικόνα")
        self._empty.setDefaultTextColor(QColor("#8e97ab"))

    @property
    def has_image(self) -> bool:
        return not self.image.isNull()

    def set_path(self, path: Path | None) -> None:
        if path is None:
            self.set_image(QImage())
            return
        reader = QImageReader(str(path))
        reader.setAutoTransform(True)
        image = reader.read()
        if image.isNull():
            raise ValueError(f"Η εικόνα δεν διαβάζεται: {path}\n{reader.errorString()}")
        self.set_image(image)

    def set_image(self, image: QImage) -> None:
        self._updating = True
        try:
            self.scene().clear()
            self.image_item = None
            self.image = image.copy()
            if image.isNull():
                self._empty = self.scene().addText("Επίλεξε εικόνα")
                self._empty.setDefaultTextColor(QColor("#8e97ab"))
                self.setSceneRect(QRectF(0, 0, 200, 200))
            else:
                self.image_item = self.scene().addPixmap(QPixmap.fromImage(image))
                # Extra space lets both panes retain the same normalized center,
                # even if one image is narrower than the viewport.
                w, h = image.width(), image.height()
                self.setSceneRect(QRectF(-w, -h, 3 * w, 3 * h))
        finally:
            self._updating = False
        self.fit_image()

    def _fit_scale(self) -> float:
        if not self.has_image:
            return 1.0
        return max(0.001, min(
            max(1, self.viewport().width() - 16) / self.image.width(),
            max(1, self.viewport().height() - 16) / self.image.height(),
        ))

    def navigation(self) -> tuple[float, QPointF]:
        return self._zoom, QPointF(self._center)

    def _actual_center(self) -> QPointF:
        if not self.has_image:
            return QPointF(0.5, 0.5)
        center = self.mapToScene(self.viewport().rect().center())
        return QPointF(center.x() / self.image.width(), center.y() / self.image.height())

    def apply_navigation(self, zoom: float, center: QPointF, *, notify=False) -> None:
        self._zoom = max(0.1, min(32.0, zoom))
        self._center = QPointF(center)
        if not self.has_image:
            return
        self._updating = True
        try:
            factor = self._fit_scale() * self._zoom
            self.setTransform(QTransform.fromScale(factor, factor))
            self.centerOn(center.x() * self.image.width(), center.y() * self.image.height())
            self._center = self._actual_center()
        finally:
            self._updating = False
        if notify:
            self._emit_navigation()

    def fit_image(self) -> None:
        self.apply_navigation(1.0, QPointF(0.5, 0.5), notify=True)

    def actual_pixels(self) -> None:
        self.apply_navigation(1.0 / self._fit_scale(), self.navigation()[1], notify=True)

    def zoom_by(self, factor: float) -> None:
        zoom, center = self.navigation()
        self.apply_navigation(zoom * factor, center, notify=True)

    def wheelEvent(self, event) -> None:
        if not self.has_image:
            event.ignore()
            return
        position = event.position().toPoint()
        before = self.mapToScene(position)
        self.apply_navigation(self._zoom * (1.2 if event.angleDelta().y() > 0 else 1 / 1.2), self.navigation()[1])
        after = self.mapToScene(position)
        center = self.mapToScene(self.viewport().rect().center()) + before - after
        normalized = QPointF(center.x() / self.image.width(), center.y() / self.image.height())
        self.apply_navigation(self._zoom, normalized, notify=True)
        event.accept()

    def resizeEvent(self, event) -> None:
        state = self.navigation()
        self._updating = True
        try:
            super().resizeEvent(event)
        finally:
            self._updating = False
        self.apply_navigation(*state)

    def scrollContentsBy(self, dx, dy) -> None:
        super().scrollContentsBy(dx, dy)
        if getattr(self, "_panning", False):
            self._emit_navigation()

    def mousePressEvent(self, event):
        self._panning = event.button() == Qt.MouseButton.LeftButton
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        super().mouseReleaseEvent(event)
        if self._panning:
            self._emit_navigation()
        self._panning = False

    def keyPressEvent(self, event):
        self._panning = True
        try:
            super().keyPressEvent(event)
            self._emit_navigation()
        finally:
            self._panning = False

    def _emit_navigation(self) -> None:
        if not self._updating and self.has_image:
            self._center = self._actual_center()
            self.navigation_changed.emit(*self.navigation())
