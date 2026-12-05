"""Brush/eraser and crop overlays in source-image pixels, never on the original."""

import math

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QGraphicsView

from app.ui.image_studio.viewer import ImageView


class EditCanvas(ImageView):
    mask_changed = Signal()
    crop_changed = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.tool = "pan"
        self.brush_size = 36
        self._mask = QImage()
        self._overlay = QImage()
        self._overlay_item = None
        self._crop_item = None
        self._mask_touched = False
        self._last_point = None
        self._crop_anchor = None

    def set_image(self, image):
        self._overlay_item = self._crop_item = None
        super().set_image(image)
        self._mask_touched = False
        self._last_point = self._crop_anchor = None
        self._mask = QImage(image.size(), QImage.Format.Format_RGBA8888)
        self._mask.fill(QColor(0, 0, 0, 255))
        self._overlay = QImage(image.size(), QImage.Format.Format_ARGB32_Premultiplied)
        self._overlay.fill(Qt.GlobalColor.transparent)
        if self.has_image:
            self._overlay_item = self.scene().addPixmap(QPixmap.fromImage(self._overlay))
            self._overlay_item.setZValue(1)
            pen = QPen(QColor("#f4a623"), 0, Qt.PenStyle.DashLine)
            self._crop_item = self.scene().addRect(QRectF(), pen)
            self._crop_item.setZValue(2)
        self.mask_changed.emit()
        self.crop_changed.emit(None)

    def set_tool(self, tool):
        if tool not in ("pan", "brush", "erase", "crop"):
            raise ValueError("Unknown image tool")
        self.tool = tool
        self._last_point = self._crop_anchor = None
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag if tool == "pan" else QGraphicsView.DragMode.NoDrag)
        self.viewport().setCursor(Qt.CursorShape.OpenHandCursor if tool == "pan" else Qt.CursorShape.CrossCursor)

    def set_brush_size(self, size):
        self.brush_size = max(1, min(512, size))

    @property
    def has_mask(self):
        return self._mask_touched

    def mask_png(self):
        if not self.has_image or not self._mask_touched:
            return None
        data = QByteArray()
        buffer = QBuffer(data)
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        if not self._mask.save(buffer, "PNG"):
            raise ValueError("Δεν ήταν δυνατή η εξαγωγή μάσκας.")
        buffer.close()
        return bytes(data)

    def clear_mask(self):
        self._mask.fill(QColor(0, 0, 0, 255))
        self._overlay.fill(Qt.GlobalColor.transparent)
        self._mask_touched = False
        if self._overlay_item is not None:
            self._overlay_item.setPixmap(QPixmap.fromImage(self._overlay))
        self.mask_changed.emit()

    def set_overlay_visibility(self, *, mask: bool, crop: bool):
        if self._overlay_item is not None:
            self._overlay_item.setVisible(mask)
        if self._crop_item is not None:
            self._crop_item.setVisible(crop)

    def paint_segment(self, start: QPointF, end: QPointF, erase=False):
        if not self.has_image:
            return
        for image, overlay in ((self._mask, False), (self._overlay, True)):
            painter = QPainter(image)
            painter.setCompositionMode(
                QPainter.CompositionMode.CompositionMode_Clear if (erase == overlay)
                else QPainter.CompositionMode.CompositionMode_Source
            )
            pen = QPen(QColor(244, 166, 35, 125) if overlay else QColor(0, 0, 0, 255),
                       self.brush_size, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
            painter.setPen(pen)
            if start == end:
                painter.drawPoint(start)
            else:
                painter.drawLine(start, end)
            painter.end()
        self._mask_touched = True
        self._overlay_item.setPixmap(QPixmap.fromImage(self._overlay))
        self.mask_changed.emit()

    def set_crop(self, rect: QRectF):
        if self._crop_item is not None:
            self._crop_item.setRect(rect.normalized().intersected(QRectF(self.image.rect())))
        self.crop_changed.emit(self.crop_box())

    def crop_box(self):
        if self._crop_item is None or self._crop_item.rect().isEmpty():
            return None
        rect = self._crop_item.rect()
        return (max(0, math.floor(rect.left())), max(0, math.floor(rect.top())),
                min(self.image.width(), math.ceil(rect.right())),
                min(self.image.height(), math.ceil(rect.bottom())))

    def clear_crop(self):
        if self._crop_item is not None:
            self._crop_item.setRect(QRectF())
        self.crop_changed.emit(None)

    def _point(self, position):
        point = self.mapToScene(position)
        return QPointF(max(0, min(self.image.width(), point.x())),
                       max(0, min(self.image.height(), point.y())))

    def mousePressEvent(self, event):
        if self.tool == "pan" or event.button() != Qt.MouseButton.LeftButton or not self.has_image:
            return super().mousePressEvent(event)
        point = self.mapToScene(event.position().toPoint())
        if not QRectF(self.image.rect()).contains(point):
            return
        if self.tool in ("brush", "erase"):
            self._last_point = point
            self.paint_segment(point, point, self.tool == "erase")
        elif self.tool == "crop":
            self._crop_anchor = point
            self.set_crop(QRectF(point, point))
        event.accept()

    def mouseMoveEvent(self, event):
        if self.tool == "pan":
            return super().mouseMoveEvent(event)
        if event.buttons() & Qt.MouseButton.LeftButton and self.has_image:
            point = self._point(event.position().toPoint())
            if self._last_point is not None:
                self.paint_segment(self._last_point, point, self.tool == "erase")
                self._last_point = point
            elif self._crop_anchor is not None:
                self.set_crop(QRectF(self._crop_anchor, point))
        event.accept()

    def mouseReleaseEvent(self, event):
        if self.tool == "pan":
            return super().mouseReleaseEvent(event)
        self._last_point = self._crop_anchor = None
        event.accept()
