"""Props Library page."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QVBoxLayout,
    QWidget,
)

from app.schemas.constants import PROP_ROLES, PROP_TYPES
from app.ui.base_studio import BaseStudioPage
from app.ui.dialogs import populate_series_combo


def _split_lines(text: str) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for raw in text.splitlines():
        line = raw.strip().lstrip("-•").strip()
        if line and line not in seen:
            seen.add(line)
            result.append(line)
    return result


class PropsLibraryPage(BaseStudioPage):
    entity_type = "prop"
    page_title = "Αντικείμενα"
    page_subtitle = (
        "Επαναχρησιμοποιούμενα props, ρούχα και αξεσουάρ με σταθερή εμφάνιση."
    )
    create_text = "Νέο αντικείμενο"
    prefix = "PRP"
    roles = PROP_ROLES
    empty_title = "Κανένα αντικείμενο ακόμη"
    empty_body = (
        "Πρόσθεσε props που επανέρχονται στις ιστορίες, όπως ένα καπέλο ή ένα "
        "διακριτικό αντικείμενο που προκαλεί το αστείο."
    )

    def build_identity_form(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        form = QFormLayout()
        form.setSpacing(8)
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("π.χ. Κόκκινο καπέλο")
        form.addRow("Όνομα", self.name_edit)
        self.series_combo = QComboBox()
        form.addRow("Σειρά", self.series_combo)
        self.type_combo = QComboBox()
        for key, label in PROP_TYPES.items():
            self.type_combo.addItem(label, key)
        form.addRow("Τύπος", self.type_combo)
        self.description_edit = QPlainTextEdit()
        self.description_edit.setFixedHeight(80)
        self.description_edit.setPlaceholderText(
            "Παλιό κόκκινο καπέλο του ψαρά, ξεθωριασμένο, με μικρή φούντα…"
        )
        form.addRow("Περιγραφή", self.description_edit)
        self.style_edit = QPlainTextEdit()
        self.style_edit.setFixedHeight(60)
        self.style_edit.setPlaceholderText("π.χ. Low-poly cartoon, απλά υλικά…")
        form.addRow("Style rules", self.style_edit)
        layout.addLayout(form)

        rules_header = QLabel("Κανόνες συνέπειας")
        rules_header.setObjectName("sectionTitle")
        layout.addWidget(rules_header)
        rules_form = QFormLayout()
        rules_form.setSpacing(8)
        self.locked_edit = QPlainTextEdit()
        self.locked_edit.setFixedHeight(70)
        self.locked_edit.setPlaceholderText("κόκκινο χρώμα\nμικρή φούντα")
        rules_form.addRow("Locked attributes", self.locked_edit)
        self.forbidden_edit = QPlainTextEdit()
        self.forbidden_edit.setFixedHeight(70)
        self.forbidden_edit.setPlaceholderText("όχι λογότυπα\nόχι αλλαγή υλικού")
        rules_form.addRow("Forbidden changes", self.forbidden_edit)
        layout.addLayout(rules_form)
        return widget

    def load_identity_form(self, entity) -> None:
        self.name_edit.setText(entity.name)
        populate_series_combo(self.series_combo, self.ctx, selected=entity.series_id)
        index = self.type_combo.findData(entity.prop_type)
        self.type_combo.setCurrentIndex(max(0, index))
        self.description_edit.setPlainText(entity.description)
        self.style_edit.setPlainText(entity.style_rules)
        self.locked_edit.setPlainText("\n".join(entity.locked_attributes or []))
        self.forbidden_edit.setPlainText("\n".join(entity.forbidden_changes or []))

    def collect_identity(self) -> dict:
        return {
            "name": self.name_edit.text().strip(),
            "series_id": self.series_combo.currentData() or None,
            "prop_type": str(self.type_combo.currentData() or "object"),
            "description": self.description_edit.toPlainText().strip(),
            "style_rules": self.style_edit.toPlainText().strip(),
            "locked_attributes": _split_lines(self.locked_edit.toPlainText()),
            "forbidden_changes": _split_lines(self.forbidden_edit.toPlainText()),
        }
