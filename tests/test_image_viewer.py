from PySide6.QtCore import QPointF, QPoint, Qt
from PySide6.QtGui import QColor, QImage
from PySide6.QtTest import QTest

from app.ui.image_studio.compare import ImageComparison


def image(width, height):
    result = QImage(width, height, QImage.Format.Format_ARGB32)
    result.fill(QColor("#db7d22"))
    return result


def test_linked_zoom_pan_and_independent_navigation(qapp):
    comparison = ImageComparison()
    comparison.resize(1000, 600)
    comparison.show()
    comparison.source.set_image(image(800, 600))
    comparison.result.set_image(image(400, 800))
    qapp.processEvents()
    comparison.source.apply_navigation(3.0, QPointF(0.7, 0.3), notify=True)
    zoom, center = comparison.result.navigation()
    assert zoom == 3.0
    assert abs(center.x() - 0.7) < 0.015 and abs(center.y() - 0.3) < 0.015
    comparison.result.apply_navigation(2.0, QPointF(0.2, 0.8), notify=True)
    assert comparison.source.navigation()[0] == 2.0
    comparison.linked.setChecked(False)
    comparison.source.zoom_by(2)
    assert comparison.result.navigation()[0] == 2.0
    comparison.linked.setChecked(True)
    assert comparison.result.navigation()[0] == comparison.source.navigation()[0]
    comparison.fit_images()
    assert comparison.source.navigation()[0] == 1.0
    comparison.source.actual_pixels()
    assert abs(comparison.source.transform().m11() - 1.0) < 0.001
    comparison.close()


def test_clearing_image_resets_view_and_preserves_other_pane(qapp):
    comparison = ImageComparison()
    comparison.source.set_image(image(80, 60))
    comparison.result.set_image(image(80, 60))
    comparison.set_result(None)
    assert not comparison.result.has_image
    assert comparison.source.has_image


def test_new_result_keeps_source_zoom_and_normalized_center(qapp, tmp_path):
    path = tmp_path / "candidate.png"
    image(300, 200).save(str(path))
    comparison = ImageComparison()
    comparison.resize(1000, 600)
    comparison.show()
    comparison.source.set_image(image(800, 600))
    comparison.result.set_image(image(800, 600))
    qapp.processEvents()
    comparison.source.apply_navigation(4, QPointF(0.7, 0.3), notify=True)
    comparison.set_result(path)
    assert comparison.source.navigation()[0] == 4
    assert comparison.result.navigation()[0] == 4
    assert abs(comparison.source.navigation()[1].x() - 0.7) < 0.015
    comparison.close()


def test_resizing_preview_retains_normalized_center(qapp):
    comparison = ImageComparison()
    comparison.resize(700, 600)
    comparison.show()
    comparison.source.set_image(image(800, 800))
    comparison.result.set_image(image(500, 650))
    qapp.processEvents()
    comparison.source.apply_navigation(1, QPointF(0.5, 0.5), notify=True)
    comparison.resize(1300, 600)
    qapp.processEvents()
    assert abs(comparison.source.navigation()[1].x() - 0.5) < 0.015
    assert abs(comparison.result.navigation()[1].x() - 0.5) < 0.015
    assert abs(comparison.source._actual_center().x() - 0.5) < 0.015
    comparison.close()


def test_mouse_drag_synchronizes_pan(qapp):
    comparison = ImageComparison()
    comparison.resize(1000, 600)
    comparison.show()
    comparison.source.set_image(image(800, 600))
    comparison.result.set_image(image(800, 600))
    qapp.processEvents()
    comparison.source.apply_navigation(3, QPointF(0.5, 0.5), notify=True)
    viewport = comparison.source.viewport()
    center = viewport.rect().center()
    QTest.mousePress(viewport, Qt.MouseButton.LeftButton, pos=center)
    QTest.mouseMove(viewport, center + QPoint(50, 20))
    QTest.mouseRelease(viewport, Qt.MouseButton.LeftButton, pos=center + QPoint(50, 20))
    qapp.processEvents()
    left, right = comparison.source.navigation()[1], comparison.result.navigation()[1]
    assert left.x() < 0.49
    assert abs(left.x() - right.x()) < 0.015 and abs(left.y() - right.y()) < 0.015
    comparison.close()
