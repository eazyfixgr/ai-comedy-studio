import io

from PIL import Image
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage
from PySide6.QtTest import QTest

from app.ui.image_studio.edit_canvas import EditCanvas


def canvas(qapp):
    result = EditCanvas()
    result.resize(600, 500)
    image = QImage(240, 160, QImage.Format.Format_ARGB32)
    image.fill(QColor("blue"))
    result.set_image(image)
    result.show()
    qapp.processEvents()
    return result


def test_brush_mask_eraser_and_reset(qapp):
    view = canvas(qapp)
    view.set_brush_size(20)
    view.paint_segment(QPointF(50, 50), QPointF(100, 50))
    with Image.open(io.BytesIO(view.mask_png())) as mask:
        assert mask.mode == "RGBA" and mask.size == (240, 160)
        assert mask.getpixel((75, 50))[3] == 0
        assert mask.getpixel((10, 10))[3] == 255
    view.paint_segment(QPointF(75, 50), QPointF(75, 50), erase=True)
    with Image.open(io.BytesIO(view.mask_png())) as mask:
        assert mask.getpixel((75, 50))[3] == 255
    assert view.image.pixelColor(75, 50) == QColor("blue")
    view.clear_mask()
    assert view.mask_png() is None
    view.close()


def test_mouse_strokes_and_crop_use_image_pixels_after_zoom(qapp):
    view = canvas(qapp)
    view.apply_navigation(2, QPointF(0.5, 0.5))
    view.set_tool("brush")
    point = view.mapFromScene(QPointF(120, 80))
    QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=point)
    with Image.open(io.BytesIO(view.mask_png())) as mask:
        assert mask.getpixel((120, 80))[3] == 0
    view.set_crop(QRectF(-10, -5, 100, 80))
    assert view.crop_box() == (0, 0, 90, 75)
    view.clear_crop()
    assert view.crop_box() is None
    view.close()
