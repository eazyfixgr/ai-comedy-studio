"""Side-by-side source/result comparison with linked relative zoom and pan."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QSplitter, QVBoxLayout, QWidget

from app.ui.image_studio.viewer import ImageView


class ImageComparison(QWidget):
    def __init__(self, parent=None, source_view=None):
        super().__init__(parent)
        self._syncing = False
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        toolbar = QHBoxLayout()
        self.linked = QCheckBox("Κοινό zoom / pan")
        self.linked.setChecked(True)
        self.linked.toggled.connect(self._link_changed)
        toolbar.addWidget(self.linked)
        toolbar.addStretch(1)
        for title, action in (("−", lambda: self.source.zoom_by(1 / 1.2)),
                              ("+", lambda: self.source.zoom_by(1.2)),
                              ("Fit", self.fit_images), ("100%", self.actual_pixels)):
            button = QPushButton(title)
            button.setMaximumWidth(64)
            if title == "100%":
                button.setToolTip("Πραγματικά pixels πηγής. Με σύνδεση ενεργή, το δεξί zoom είναι σχετικό προς το Fit.")
            button.clicked.connect(action)
            toolbar.addWidget(button)
        layout.addLayout(toolbar)
        split = QSplitter(Qt.Orientation.Horizontal)
        split.setChildrenCollapsible(False)
        self.source = source_view or ImageView()
        self.result = ImageView()
        self.source_label = QLabel("Πηγή / Master")
        self.result_label = QLabel("Αποτέλεσμα")
        for label, viewer in ((self.source_label, self.source), (self.result_label, self.result)):
            label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
            pane = QWidget()
            column = QVBoxLayout(pane)
            column.setContentsMargins(0, 0, 0, 0)
            column.addWidget(label)
            column.addWidget(viewer, 1)
            split.addWidget(pane)
        split.setSizes([500, 500])
        layout.addWidget(split, 1)
        hint = QLabel("Ροδέλα: zoom · Σύρσιμο: μετακίνηση · 100%: pixels πηγής")
        hint.setObjectName("muted")
        layout.addWidget(hint)
        self.source.navigation_changed.connect(self._source_changed)
        self.result.navigation_changed.connect(self._result_changed)

    def set_source(self, path, title="Πηγή / Master") -> None:
        self.source.set_path(path)
        self.source_label.setText(title)
        self.source_label.setToolTip(title)
        if self.linked.isChecked():
            self.result.apply_navigation(*self.source.navigation())

    def set_result(self, path, title="Αποτέλεσμα") -> None:
        state = self.source.navigation()
        self._syncing = True
        try:
            self.result.set_path(path)
        finally:
            self._syncing = False
        self.result_label.setText(title)
        self.result_label.setToolTip(title)
        if self.linked.isChecked():
            self.result.apply_navigation(*state)

    def _source_changed(self, zoom, center):
        self._sync(self.result, zoom, center)

    def _result_changed(self, zoom, center):
        self._sync(self.source, zoom, center)

    def _sync(self, target, zoom, center):
        if not self._syncing and self.linked.isChecked():
            self._syncing = True
            try:
                target.apply_navigation(zoom, center)
            finally:
                self._syncing = False

    def _link_changed(self, linked):
        if linked:
            self.result.apply_navigation(*self.source.navigation())

    def fit_images(self):
        self.source.fit_image()
        self.result.fit_image()

    def actual_pixels(self):
        self.source.actual_pixels()
        if not self.linked.isChecked():
            self.result.actual_pixels()
