"""Image Studio parameters and model-specific capabilities (no HTTP calls)."""

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFormLayout, QLabel, QLineEdit, QPlainTextEdit,
    QPushButton, QSpinBox, QVBoxLayout, QWidget,
)

from app.ai.providers.pricing import estimate_image_cost
from app.ai.providers.registry import provider_label
from app.schemas.constants import roles_for_entity


class ImageControls(QWidget):
    changed = Signal()
    run_requested = Signal()

    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self._updating = False
        self._mask_present = False
        self.caps = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        form = QFormLayout()
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        form.setSpacing(7)
        self.mode = QComboBox()
        for title, value in (("Νέα εικόνα", "generate"), ("Edit υπάρχουσας", "edit"), ("Τοπικό crop", "crop")):
            self.mode.addItem(title, value)
        form.addRow("Λειτουργία", self.mode)
        self.provider = QComboBox()
        form.addRow("Provider", self.provider)
        self.model = QLineEdit()
        self.model.setPlaceholderText("Image model ID")
        form.addRow("Μοντέλο", self.model)
        self.size = QComboBox()
        form.addRow("Σύνθεση", self.size)
        self.quality = QComboBox()
        form.addRow("Ποιότητα", self.quality)
        self.count = QSpinBox()
        self.count.setRange(1, 4)
        form.addRow("Αποτελέσματα", self.count)
        self.role = QComboBox()
        form.addRow("Ρόλος", self.role)
        for combo in (self.mode, self.provider, self.size, self.quality, self.role):
            combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            combo.setMinimumContentsLength(12)
        layout.addLayout(form)
        self.capability_label = QLabel()
        self.capability_label.setWordWrap(True)
        self.capability_label.setObjectName("muted")
        layout.addWidget(self.capability_label)
        self.state_hint = QLabel("")
        self.state_hint.setWordWrap(True)
        layout.addWidget(self.state_hint)
        self.instruction = QPlainTextEdit()
        self.instruction.setPlaceholderText("π.χ. Άλλαξε μόνο την έκφραση του Bob. Κράτησε ρούχα και σκηνικό.")
        self.instruction.setMinimumHeight(100)
        self.instruction.setMaximumHeight(160)
        layout.addWidget(self.instruction)
        self.unmasked_fallback = QCheckBox("Επιτρέπω edit\nχωρίς μάσκα")
        self.unmasked_fallback.hide()
        layout.addWidget(self.unmasked_fallback)
        self.unmasked_notice = QLabel("Image-guided edit: επιτρέπεται αλλαγή ολόκληρης της εικόνας.")
        self.unmasked_notice.setWordWrap(True)
        self.unmasked_notice.setObjectName("muted")
        self.unmasked_notice.hide()
        layout.addWidget(self.unmasked_notice)
        self.estimate = QLabel()
        self.estimate.setObjectName("muted")
        self.estimate.setWordWrap(True)
        layout.addWidget(self.estimate)
        self.run_button = QPushButton("Παραγωγή νέας εικόνας")
        self.run_button.setProperty("variant", "primary")
        self.run_button.clicked.connect(self.run_requested.emit)
        layout.addWidget(self.run_button)
        note = QLabel("Κάθε αποτέλεσμα αποθηκεύεται ως νέα πρόταση. Η έγκριση γίνεται ξεχωριστά.")
        note.setWordWrap(True)
        note.setObjectName("muted")
        layout.addWidget(note)
        layout.addStretch(1)
        self.refresh_providers()
        self.set_entity_type("character")
        self.provider.currentIndexChanged.connect(self._provider_changed)
        self.model.textChanged.connect(self._model_changed)
        self.mode.currentIndexChanged.connect(self._state_changed)
        self.count.valueChanged.connect(self._state_changed)
        self.quality.currentIndexChanged.connect(self._state_changed)
        self.unmasked_fallback.toggled.connect(self._state_changed)
        self._provider_changed()

    def refresh_providers(self):
        current = self.provider.currentData() or self.ctx.registry.default_name("image")
        self.provider.blockSignals(True)
        self.provider.clear()
        available = self.ctx.registry.availability("image")
        for name in self.ctx.registry.names("image"):
            self.provider.addItem(provider_label(name) + ("" if available.get(name) else " — χωρίς key"), name)
        self.provider.setCurrentIndex(max(0, self.provider.findData(current)))
        self.provider.blockSignals(False)

    def set_entity_type(self, entity_type):
        self.role.clear()
        self.role.addItem("Παραλλαγή εικόνας", "variation")
        for key, label in roles_for_entity(entity_type).items():
            if key != "master":
                self.role.addItem(label, key)

    def _provider_changed(self):
        name = self.provider.currentData() or "mock"
        self.model.setText(str(self.ctx.settings.get(f"providers.image.{name}_model", "mock-image-v1")))
        self._model_changed()

    def _model_changed(self, *_args):
        if self._updating:
            return
        self._updating = True
        try:
            provider = self.ctx.factory.create_image(self.provider.currentData() or "mock", api_key="")
            self.caps = provider.image_capabilities(self.model.text().strip())
            old_size, old_quality = self.size.currentData(), self.quality.currentData()
            self.size.clear()
            for value in self.caps.image_sizes:
                self.size.addItem(value, value)
            target = old_size or self.ctx.settings.get("providers.image.size", "1024x1024")
            self.size.setCurrentIndex(max(0, self.size.findData(target)))
            self.quality.clear()
            if not self.caps.image_qualities:
                self.quality.addItem("Αυτόματα", None)
            else:
                for value in self.caps.image_qualities:
                    self.quality.addItem(value, value)
                target = old_quality or self.ctx.settings.get("providers.image.quality", "medium")
                self.quality.setCurrentIndex(max(0, self.quality.findData(target)))
            self.unmasked_fallback.setChecked(False)
        finally:
            self._updating = False
        self._state_changed()

    def set_mask_present(self, present):
        if self._mask_present == present:
            return
        self._mask_present = present
        self._state_changed()

    def _state_changed(self, *_args):
        if self._updating or self.caps is None:
            return
        mode = self.mode.currentData()
        local = mode == "crop"
        self.instruction.setPlaceholderText(
            "Περίγραψε τη νέα εικόνα. Οι ταυτότητες βασίζονται στα επιλεγμένα Refs."
            if mode == "generate" else "π.χ. Άλλαξε μόνο την έκφραση. Κράτησε ρούχα και σκηνικό."
        )
        for widget in (self.provider, self.model, self.size, self.quality, self.count, self.instruction):
            widget.setEnabled(not local)
        self.quality.setEnabled(not local and bool(self.caps.image_qualities))
        fallback_visible = mode == "edit" and self._mask_present and not self.caps.supports_masks
        self.unmasked_fallback.setVisible(fallback_visible)
        self.unmasked_notice.setVisible(fallback_visible)
        self.capability_label.setText(
            "Τοπική αποκοπή σε νέο PNG, χωρίς API κλήση." if local else
            f"References έως {self.caps.max_references} με την πηγή · "
            f"Edit: {'ναι' if self.caps.supports_edits else 'όχι'} · "
            f"Mask: {'ναι' if self.caps.supports_masks else 'όχι'}\n{self.caps.notes}"
        )
        cost = self.estimated_cost()
        self.estimate.setText("Κόστος: $0.000 (τοπικά)" if local else
                              "Εκτίμηση κόστους: άγνωστη" if cost is None else f"Εκτίμηση: ${cost:.3f}")
        self.run_button.setText({"generate": "Παραγωγή εικόνας", "edit": "Εκτέλεση edit", "crop": "Αποθήκευση crop"}[mode])
        self.changed.emit()

    def estimated_cost(self):
        if self.mode.currentData() == "crop" or self.provider.currentData() == "mock":
            return 0.0
        return estimate_image_cost(self.provider.currentData(), self.model.text().strip(), self.count.value(), self.quality.currentData())

    def parameters(self):
        return {
            "action": self.mode.currentData(), "provider_name": self.provider.currentData(),
            "model": self.model.text().strip(), "size": self.size.currentData(),
            "quality": self.quality.currentData(), "count": self.count.value(),
            "instruction": self.instruction.toPlainText().strip(),
            "reference_role": self.role.currentData(),
            "allow_unmasked_fallback": self.unmasked_fallback.isChecked(),
        }
