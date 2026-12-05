"""Small modal dialogs."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.context import AppContext
from app.schemas.constants import (
    ISSUE_NOTE,
    LOCATION_TYPES,
    PROP_TYPES,
    roles_for_entity,
)
from app.ui.theme import set_button_variant
from app.ui.helpers import show_error


def _dialog_buttons(dialog: QDialog, ok_text: str = "Αποθήκευση") -> QDialogButtonBox:
    buttons = QDialogButtonBox(
        QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
    )
    buttons.button(QDialogButtonBox.StandardButton.Ok).setText(ok_text)
    buttons.button(QDialogButtonBox.StandardButton.Ok).setProperty("variant", "primary")
    buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Άκυρο")
    set_button_variant(
        buttons.button(QDialogButtonBox.StandardButton.Ok), "primary"
    )
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    return buttons


def populate_series_combo(
    combo: QComboBox,
    ctx: AppContext,
    allow_none: bool = True,
    none_label: str = "Χωρίς σειρά",
    selected: str | None = None,
) -> None:
    combo.clear()
    if allow_none:
        combo.addItem(none_label, None)
    for series in ctx.repos.series.list():
        combo.addItem(series.name, series.id)
    if selected:
        index = combo.findData(selected)
        if index >= 0:
            combo.setCurrentIndex(index)


class NewSeriesDialog(QDialog):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle("Νέα σειρά")
        self.setMinimumWidth(460)
        layout = QVBoxLayout(self)
        intro = QLabel(
            "Η σειρά κρατά τον μόνιμο κόσμο: χαρακτήρες, τοποθεσίες, ύφος και φωνές."
        )
        intro.setObjectName("muted")
        intro.setWordWrap(True)
        layout.addWidget(intro)
        form = QFormLayout()
        form.setSpacing(10)
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("π.χ. Bob & Anna")
        self.description_edit = QPlainTextEdit()
        self.description_edit.setPlaceholderText(
            "Σύντομη περιγραφή του κόσμου και του τύπου χιούμορ…"
        )
        self.description_edit.setFixedHeight(90)
        form.addRow("Όνομα σειράς", self.name_edit)
        form.addRow("Περιγραφή", self.description_edit)
        layout.addLayout(form)
        layout.addWidget(_dialog_buttons(self, "Δημιουργία"))

    def values(self) -> tuple[str, str]:
        return self.name_edit.text().strip(), self.description_edit.toPlainText().strip()


class NewEntityDialog(QDialog):
    def __init__(
        self,
        ctx: AppContext,
        entity_type: str,
        parent: QWidget | None = None,
        default_series_id: str | None = None,
    ):
        super().__init__(parent)
        self.entity_type = entity_type
        titles = {
            "character": ("Νέος χαρακτήρας", "Όνομα χαρακτήρα", "Νέος χαρακτήρας"),
            "location": ("Νέα τοποθεσία", "Όνομα τοποθεσίας", "Νέα τοποθεσία"),
            "prop": ("Νέο αντικείμενο", "Όνομα αντικειμένου", "Νέο αντικείμενο"),
        }
        window_title, name_label, placeholder = titles.get(
            entity_type, ("Νέα εγγραφή", "Όνομα", "Νέα εγγραφή")
        )
        self.setWindowTitle(window_title)
        self.setMinimumWidth(480)
        layout = QVBoxLayout(self)
        form = QFormLayout()
        form.setSpacing(10)

        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText(placeholder)
        form.addRow(name_label, self.name_edit)

        self.series_combo = QComboBox()
        populate_series_combo(
            self.series_combo, ctx, selected=default_series_id
        )
        form.addRow("Σειρά", self.series_combo)

        self.type_combo: QComboBox | None = None
        if entity_type == "location":
            self.type_combo = QComboBox()
            for key, label in LOCATION_TYPES.items():
                self.type_combo.addItem(label, key)
            form.addRow("Τύπος", self.type_combo)
        elif entity_type == "prop":
            self.type_combo = QComboBox()
            for key, label in PROP_TYPES.items():
                self.type_combo.addItem(label, key)
            form.addRow("Τύπος", self.type_combo)

        self.description_edit = QPlainTextEdit()
        self.description_edit.setFixedHeight(90)
        self.description_edit.setPlaceholderText(
            "Περιγραφή για τα prompts και το AI Director…"
        )
        form.addRow("Περιγραφή", self.description_edit)
        layout.addLayout(form)
        layout.addWidget(_dialog_buttons(self, "Δημιουργία"))
        self.name_edit.setFocus()

    def values(self) -> dict:
        return {
            "name": self.name_edit.text().strip(),
            "series_id": self.series_combo.currentData() or None,
            "type_key": self.type_combo.currentData() if self.type_combo else None,
            "description": self.description_edit.toPlainText().strip(),
        }


class NewEpisodeDialog(QDialog):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle("Νέο επεισόδιο")
        self.setMinimumWidth(460)
        layout = QVBoxLayout(self)
        form = QFormLayout()
        form.setSpacing(10)
        self.title_edit = QLineEdit()
        self.title_edit.setPlaceholderText("π.χ. Ο σκύλος με το καπέλο")
        self.premise_edit = QPlainTextEdit()
        self.premise_edit.setFixedHeight(90)
        self.premise_edit.setPlaceholderText("Η βασική ιδέα του επεισοδίου…")
        form.addRow("Τίτλος", self.title_edit)
        form.addRow("Ιδέα", self.premise_edit)
        layout.addLayout(form)
        layout.addWidget(_dialog_buttons(self, "Δημιουργία"))

    def values(self) -> tuple[str, str]:
        return self.title_edit.text().strip(), self.premise_edit.toPlainText().strip()


class ImportReferenceDialog(QDialog):
    def __init__(self, entity_type: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle("Εισαγωγή εικόνας")
        self.setMinimumWidth(540)
        layout = QVBoxLayout(self)
        intro = QLabel(
            "Η εικόνα αντιγράφεται στη βιβλιοθήκη του project. Δεν καλείται AI "
            "provider. Αν δεν εγκριθεί τώρα, θα εμφανιστεί στα «Προς έλεγχο»."
        )
        intro.setObjectName("muted")
        intro.setWordWrap(True)
        layout.addWidget(intro)

        form = QFormLayout()
        form.setSpacing(8)
        file_row = QHBoxLayout()
        self.file_edit = QLineEdit()
        self.file_edit.setReadOnly(True)
        self.file_edit.setPlaceholderText("Επίλεξε PNG, JPG ή WebP…")
        browse = QPushButton("Αρχείο…")
        set_button_variant(browse, "ghost")
        browse.clicked.connect(self._browse)
        file_row.addWidget(self.file_edit, 1)
        file_row.addWidget(browse)
        form.addRow("Αρχείο", file_row)

        self.role_combo = QComboBox()
        for role, label in roles_for_entity(entity_type).items():
            if role == "master_archived":
                continue
            self.role_combo.addItem(label, role)
        form.addRow("Ρόλος", self.role_combo)
        layout.addLayout(form)

        self.approve_check = QCheckBox(
            "Έγκριση αμέσως (χωρίς να περάσει από «Προς έλεγχο»)"
        )
        layout.addWidget(self.approve_check)
        note = QLabel(
            "Για master εικόνα, οι προηγούμενες εγκεκριμένες εικόνες "
            "αρχειοθετούνται αλλά δεν διαγράφονται."
        )
        note.setObjectName("muted")
        note.setWordWrap(True)
        layout.addWidget(note)
        layout.addWidget(_dialog_buttons(self, "Εισαγωγή"))
        self._path: Path | None = None

    def _browse(self) -> None:
        filename, _filter = QFileDialog.getOpenFileName(
            self,
            "Επιλογή εικόνας",
            str(Path.home() / "Pictures"),
            "Εικόνες (*.png *.jpg *.jpeg *.webp)",
        )
        if filename:
            self._path = Path(filename)
            self.file_edit.setText(filename)

    def values(self) -> tuple[Path | None, str, bool]:
        return (
            self._path,
            str(self.role_combo.currentData() or "master"),
            self.approve_check.isChecked(),
        )

    def accept(self) -> None:
        path, _role, _approve = self.values()
        if path is None or not path.is_file():
            show_error(self, "Εισαγωγή εικόνας", "Διάλεξε πρώτα ένα έγκυρο αρχείο εικόνας.")
            return
        super().accept()


class ConsistencyReportDialog(QDialog):
    def __init__(
        self,
        report: dict,
        provider_label: str = "",
        warnings: list[str] | None = None,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self.setWindowTitle("Consistency report")
        self.setMinimumWidth(560)
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        verdict = str(report.get("verdict", "needs_review"))
        verdict_labels = {
            "approved": "Συνεπές",
            "needs_review": "Χρειάζεται έλεγχο",
            "rejected": "Ασυνεπές",
        }
        overall = report.get("overall_score")
        title = QLabel(
            f"{verdict_labels.get(verdict, verdict)}"
            + (f" · {float(overall) * 100:.0f}%" if isinstance(overall, (int, float)) else "")
        )
        title.setObjectName("heroTitle")
        layout.addWidget(title)

        provider_line = QLabel(
            f"Provider: {provider_label or report.get('provider', '—')} · "
            "Οι βαθμολογίες είναι συμβουλευτικές."
        )
        provider_line.setObjectName("muted")
        provider_line.setWordWrap(True)
        layout.addWidget(provider_line)

        checks = report.get("checks") or {}
        if isinstance(checks, dict) and checks:
            check_labels = {
                "character_identity": "Ταυτότητα χαρακτήρα",
                "outfit": "Ρούχα / αξεσουάρ",
                "location_identity": "Ταυτότητα τοποθεσίας",
                "colors": "Χρώματα",
                "props_and_layout": "Αντικείμενα / διάταξη",
                "composition": "Σύνθεση πλάνου",
                "deformations": "Παραμορφώσεις",
            }
            form = QFormLayout()
            form.setSpacing(6)
            for key, value in checks.items():
                if isinstance(value, (int, float)):
                    label = QLabel(f"{float(value) * 100:.0f}%")
                    if value >= 0.9:
                        label.setStyleSheet("color: #3ecf8e; font-weight: 600;")
                    elif value >= 0.75:
                        label.setStyleSheet("color: #ffc857; font-weight: 600;")
                    else:
                        label.setStyleSheet("color: #ff5c6c; font-weight: 600;")
                    form.addRow(check_labels.get(key, key), label)
                else:
                    form.addRow(check_labels.get(key, key), QLabel(str(value)))
            layout.addLayout(form)

        issues = report.get("issues") or []
        if issues:
            issues_label = QLabel("Ευρήματα")
            issues_label.setObjectName("sectionTitle")
            layout.addWidget(issues_label)
            for issue in issues[:8]:
                item = QLabel(f"• {issue}")
                item.setWordWrap(True)
                item.setObjectName("muted")
                layout.addWidget(item)

        summary = report.get("summary")
        if summary:
            summary_label = QLabel(str(summary))
            summary_label.setWordWrap(True)
            layout.addWidget(summary_label)

        for warning in warnings or []:
            warning_label = QLabel(f"Προσοχή: {warning}")
            warning_label.setWordWrap(True)
            warning_label.setObjectName("muted")
            layout.addWidget(warning_label)

        note = QLabel(ISSUE_NOTE)
        note.setObjectName("muted")
        note.setWordWrap(True)
        layout.addWidget(note)

        layout.addStretch(1)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.button(QDialogButtonBox.StandardButton.Close).setText("Κλείσιμο")
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self.accept)
        layout.addWidget(buttons)
