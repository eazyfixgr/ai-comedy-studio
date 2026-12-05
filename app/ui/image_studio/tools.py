"""Source editing tools stay available when side panels are hidden for preview."""

from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QPushButton, QSpinBox, QVBoxLayout, QWidget


class SourceTools(QWidget):
    def __init__(self, canvas, parent=None):
        super().__init__(parent)
        self.canvas = canvas
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        top = QHBoxLayout()
        self.tool = QComboBox()
        for title, value in (("Μετακίνηση", "pan"), ("Πινέλο μάσκας", "brush"), ("Γόμα", "erase"), ("Περιοχή crop", "crop")):
            self.tool.addItem(title, value)
        self.tool.currentIndexChanged.connect(lambda: canvas.set_tool(self.tool.currentData()))
        top.addWidget(self.tool)
        self.brush_size = QSpinBox()
        self.brush_size.setRange(1, 512)
        self.brush_size.setValue(36)
        self.brush_size.setSuffix(" px")
        self.brush_size.setToolTip("Διάμετρος πινέλου σε pixels της αρχικής εικόνας")
        self.brush_size.valueChanged.connect(canvas.set_brush_size)
        top.addWidget(self.brush_size)
        self.status = QLabel("")
        self.status.setObjectName("muted")
        top.addWidget(self.status, 1)
        layout.addLayout(top)
        bottom = QHBoxLayout()
        clear = QPushButton("Καθαρισμός μάσκας")
        clear.clicked.connect(canvas.clear_mask)
        bottom.addWidget(clear)
        clear_crop = QPushButton("Καθαρισμός crop")
        clear_crop.clicked.connect(canvas.clear_crop)
        bottom.addWidget(clear_crop)
        bottom.addStretch(1)
        layout.addLayout(bottom)
        canvas.mask_changed.connect(self._status)
        canvas.crop_changed.connect(self._status)
        self.set_mode("generate", False)

    def set_mode(self, mode, supports_masks):
        for index in (1, 2):
            self.tool.model().item(index).setEnabled(mode == "edit" and supports_masks)
        self.tool.model().item(3).setEnabled(mode == "crop")
        selected = self.tool.currentData()
        if mode == "crop":
            self.tool.setCurrentIndex(3)
        elif selected == "crop" or (selected in ("brush", "erase") and not supports_masks) or mode == "generate":
            self.tool.setCurrentIndex(0)
        self.canvas.set_overlay_visibility(mask=mode == "edit", crop=mode == "crop")
        if self.canvas.tool != self.tool.currentData():
            self.canvas.set_tool(self.tool.currentData())
        self.brush_size.setEnabled(mode == "edit" and supports_masks)

    def _status(self, *_args):
        box = self.canvas.crop_box()
        self.status.setText(
            ("Μάσκα έτοιμη · " if self.canvas.has_mask else "")
            + (f"Crop {box[2] - box[0]}×{box[3] - box[1]}" if box else "")
        )
