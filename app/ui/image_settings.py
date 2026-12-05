"""Image provider controls and advisory estimates, independent of studio layout."""

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QComboBox, QFrame, QHBoxLayout, QLabel, QVBoxLayout

from app.ai.providers.pricing import estimate_image_cost
from app.ai.providers.registry import provider_label


class ImageSettingsBar(QFrame):
    changed = Signal()

    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.setProperty("card", True)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(14)
        self.provider_combo = self._combo(layout, "Provider εικόνων")
        self.size_combo = self._combo(layout, "Μέγεθος")
        self.quality_combo = self._combo(layout, "Ποιότητα")
        column = QVBoxLayout()
        label = QLabel("Εκτίμηση κόστους")
        label.setObjectName("muted")
        self.estimate_label = QLabel("—")
        self.estimate_label.setObjectName("mono")
        column.addWidget(label)
        column.addWidget(self.estimate_label)
        layout.addLayout(column)
        self.refresh(reset_defaults=True)
        self.provider_combo.currentIndexChanged.connect(self._provider_changed)
        for combo in (self.size_combo, self.quality_combo):
            combo.currentIndexChanged.connect(self._on_change)

    @staticmethod
    def _combo(layout, title):
        column = QVBoxLayout()
        label = QLabel(title)
        label.setObjectName("muted")
        combo = QComboBox()
        combo.setMinimumWidth(150)
        column.addWidget(label)
        column.addWidget(combo)
        layout.addLayout(column)
        return combo

    def refresh(self, reset_defaults: bool = False) -> None:
        current = self.provider_combo.currentData()
        self.provider_combo.blockSignals(True)
        self.provider_combo.clear()
        available = self.ctx.registry.availability("image")
        for name in self.ctx.registry.names("image"):
            suffix = "" if available.get(name) else " — χωρίς key"
            self.provider_combo.addItem(provider_label(name) + suffix, name)
        target = self.ctx.registry.default_name("image") if reset_defaults else current
        self.provider_combo.setCurrentIndex(max(0, self.provider_combo.findData(target or "mock")))
        self.provider_combo.blockSignals(False)
        self._configure_capabilities(reset_defaults)
        self._update_estimate()

    def _configure_capabilities(self, reset_defaults=False):
        provider = self.ctx.factory.create_image(self.provider_name(), api_key="")
        caps = provider.image_capabilities(self.model_name())
        for combo, values, key, default in (
            (self.size_combo, caps.image_sizes, "size", "1024x1024"),
            (self.quality_combo, caps.image_qualities, "quality", "medium"),
        ):
            current = combo.currentData()
            target = self.ctx.settings.get(f"providers.image.{key}", default) if reset_defaults else current
            combo.blockSignals(True)
            combo.clear()
            for value in values:
                combo.addItem(value, value)
            if not values and key == "quality":
                combo.addItem("Αυτόματα", None)
            combo.setCurrentIndex(max(0, combo.findData(target)))
            combo.blockSignals(False)
        self.quality_combo.setEnabled(bool(caps.image_qualities))
        self.setToolTip(f"{self.model_name()}: {caps.notes}")

    def _provider_changed(self):
        self._configure_capabilities(True)
        self._on_change()

    def _on_change(self) -> None:
        self._update_estimate()
        self.changed.emit()

    def provider_name(self) -> str:
        return str(self.provider_combo.currentData() or "mock")

    def size(self) -> str:
        return str(self.size_combo.currentData() or "1024x1024")

    def quality(self) -> str | None:
        return self.quality_combo.currentData()

    def model_name(self) -> str:
        name = self.provider_name()
        return str(self.ctx.settings.get(f"providers.image.{name}_model", "mock-image-v1"))

    def estimate_cost(self, count=1):
        if self.provider_name() == "mock":
            return 0.0
        return estimate_image_cost(self.provider_name(), self.model_name(), count, self.quality())

    def _update_estimate(self) -> None:
        value = self.estimate_cost()
        self.estimate_label.setText("—" if value is None else f"${value:.3f} / εικόνα")
        self.estimate_label.setToolTip("Κατά προσέγγιση τιμή, όχι τελική χρέωση.")

    def set_provider(self, name: str) -> None:
        index = self.provider_combo.findData(name)
        if index >= 0:
            self.provider_combo.setCurrentIndex(index)
