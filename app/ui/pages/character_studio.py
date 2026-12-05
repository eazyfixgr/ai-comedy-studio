"""Character Studio page."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QVBoxLayout,
    QWidget,
)

from app.schemas.constants import CHARACTER_ROLES
from app.ui.base_studio import BaseStudioPage
from app.ui.dialogs import populate_series_combo
from app.ui.helpers import show_error
from app.ui.widgets import InfoBanner, SectionHeader, make_primary


def _split_lines(text: str) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for raw in text.splitlines():
        line = raw.strip().lstrip("-•").strip()
        if line and line not in seen:
            seen.add(line)
            result.append(line)
    return result


class CharacterStudioPage(BaseStudioPage):
    entity_type = "character"
    page_title = "Χαρακτήρες"
    page_subtitle = (
        "Μόνιμες ταυτότητες με εγκεκριμένες εικόνες αναφοράς, εκφράσεις, στάσεις "
        "και σταθερή φωνή."
    )
    create_text = "Νέος χαρακτήρας"
    prefix = "CHR"
    roles = CHARACTER_ROLES
    empty_title = "Κανένας χαρακτήρας ακόμη"
    empty_body = (
        "Ξεκίνα με τον βασικό χαρακτήρα της σειράς. Η πρώτη εγκεκριμένη εικόνα "
        "θα γίνει το master reference για όλα τα επεισόδια."
    )

    def build_identity_form(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        form = QFormLayout()
        form.setSpacing(8)
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("π.χ. Bob")
        form.addRow("Όνομα", self.name_edit)
        self.series_combo = QComboBox()
        form.addRow("Σειρά", self.series_combo)
        self.description_edit = QPlainTextEdit()
        self.description_edit.setFixedHeight(80)
        self.description_edit.setPlaceholderText(
            "Φαλακρός cartoon άντρας 40 ετών, στρογγυλό κεφάλι, έντονα φρύδια…"
        )
        form.addRow("Περιγραφή", self.description_edit)
        self.outfit_edit = QLineEdit()
        self.outfit_edit.setPlaceholderText("π.χ. πορτοκαλί μπλούζα, μαύρο παντελόνι")
        form.addRow("Default outfit", self.outfit_edit)
        self.style_edit = QPlainTextEdit()
        self.style_edit.setFixedHeight(60)
        self.style_edit.setPlaceholderText(
            "π.χ. Low-poly 3D cartoon, καθαρές γεωμετρίες, ζεστός φωτισμός…"
        )
        form.addRow("Style rules", self.style_edit)
        layout.addLayout(form)

        rules_header = QLabel("Κανόνες συνέπειας")
        rules_header.setObjectName("sectionTitle")
        layout.addWidget(rules_header)
        rules_hint = QLabel(
            "Γραμμή ανά κανόνα. Τα locked attributes μπαίνουν στο prompt ως "
            "υποχρεωτικά· τα forbidden changes ως απαγορεύσεις."
        )
        rules_hint.setObjectName("muted")
        rules_hint.setWordWrap(True)
        layout.addWidget(rules_hint)
        rules_form = QFormLayout()
        rules_form.setSpacing(8)
        self.locked_edit = QPlainTextEdit()
        self.locked_edit.setFixedHeight(80)
        self.locked_edit.setPlaceholderText(
            "φαλακρό κεφάλι\nπορτοκαλί μπλούζα\nμαύρα φρύδια"
        )
        rules_form.addRow("Locked attributes", self.locked_edit)
        self.forbidden_edit = QPlainTextEdit()
        self.forbidden_edit.setFixedHeight(80)
        self.forbidden_edit.setPlaceholderText(
            "όχι γυαλιά\nόχι αλλαγή χρώματος μπλούζας\nόχι νέα αξεσουάρ"
        )
        rules_form.addRow("Forbidden changes", self.forbidden_edit)
        layout.addLayout(rules_form)
        return widget

    def load_identity_form(self, entity) -> None:
        self.name_edit.setText(entity.name)
        populate_series_combo(self.series_combo, self.ctx, selected=entity.series_id)
        self.description_edit.setPlainText(entity.description)
        self.outfit_edit.setText(entity.default_outfit)
        self.style_edit.setPlainText(entity.style_rules)
        self.locked_edit.setPlainText("\n".join(entity.locked_attributes or []))
        self.forbidden_edit.setPlainText("\n".join(entity.forbidden_changes or []))

    def collect_identity(self) -> dict:
        return {
            "name": self.name_edit.text().strip(),
            "series_id": self.series_combo.currentData() or None,
            "description": self.description_edit.toPlainText().strip(),
            "default_outfit": self.outfit_edit.text().strip(),
            "style_rules": self.style_edit.toPlainText().strip(),
            "locked_attributes": _split_lines(self.locked_edit.toPlainText()),
            "forbidden_changes": _split_lines(self.forbidden_edit.toPlainText()),
        }

    def build_extra_tabs(self) -> list[tuple[str, QWidget]]:
        return [("Φωνή", self._build_voice_tab())]

    def _build_voice_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(10)
        layout.addWidget(
            SectionHeader(
                "Φωνή χαρακτήρα",
                "Το voice profile μένει σταθερό μεταξύ επεισοδίων. Η παραγωγή "
                "διαλόγων θα ενεργοποιηθεί στο Voice Studio.",
            )
        )
        form = QFormLayout()
        form.setSpacing(8)
        self.voice_provider_combo = QComboBox()
        self.voice_provider_combo.addItem("Mock (offline)", "mock")
        self.voice_provider_combo.addItem("ElevenLabs", "elevenlabs")
        form.addRow("Provider", self.voice_provider_combo)
        self.voice_id_edit = QLineEdit()
        self.voice_id_edit.setPlaceholderText("ElevenLabs Voice ID")
        form.addRow("Voice ID", self.voice_id_edit)
        self.voice_model_edit = QLineEdit()
        self.voice_model_edit.setPlaceholderText("eleven_multilingual_v2")
        form.addRow("Μοντέλο", self.voice_model_edit)
        self.voice_language_combo = QComboBox()
        self.voice_language_combo.setEditable(True)
        for code, label in (("el", "Ελληνικά"), ("en", "Αγγλικά")):
            self.voice_language_combo.addItem(label, code)
        form.addRow("Γλώσσα", self.voice_language_combo)
        self.voice_stability = QDoubleSpinBox()
        self.voice_stability.setRange(0.0, 1.0)
        self.voice_stability.setSingleStep(0.05)
        self.voice_stability.setDecimals(2)
        form.addRow("Stability", self.voice_stability)
        self.voice_similarity = QDoubleSpinBox()
        self.voice_similarity.setRange(0.0, 1.0)
        self.voice_similarity.setSingleStep(0.05)
        self.voice_similarity.setDecimals(2)
        form.addRow("Similarity", self.voice_similarity)
        self.voice_speed = QDoubleSpinBox()
        self.voice_speed.setRange(0.7, 1.2)
        self.voice_speed.setSingleStep(0.05)
        self.voice_speed.setDecimals(2)
        form.addRow("Ταχύτητα", self.voice_speed)
        layout.addLayout(form)
        note = QLabel(
            "Το Voice Studio (Milestone 5) θα δημιουργεί ξεχωριστά audio clips και "
            "υποτίτλους με timestamps."
        )
        note.setObjectName("muted")
        note.setWordWrap(True)
        layout.addWidget(note)
        self.voice_banner = InfoBanner()
        layout.addWidget(self.voice_banner)
        self.voice_save_button = make_primary(
            "Αποθήκευση φωνής", self._save_voice
        )
        layout.addWidget(self.voice_save_button, 0, Qt.AlignmentFlag.AlignLeft)
        layout.addStretch(1)
        return tab

    def on_entity_loaded(self, entity) -> None:
        self._load_voice_form(entity)

    def _load_voice_form(self, entity) -> None:
        index = self.voice_provider_combo.findData(entity.voice_provider)
        self.voice_provider_combo.setCurrentIndex(max(0, index))
        self.voice_id_edit.setText(entity.voice_id)
        self.voice_model_edit.setText(entity.voice_model)
        params = entity.voice_params or {}
        self.voice_stability.setValue(float(params.get("stability", 0.5)))
        self.voice_similarity.setValue(float(params.get("similarity", 0.75)))
        self.voice_speed.setValue(float(params.get("speed", 1.0)))
        language_index = self.voice_language_combo.findData(entity.voice_language)
        if language_index >= 0:
            self.voice_language_combo.setCurrentIndex(language_index)
        else:
            self.voice_language_combo.setEditText(entity.voice_language)
        self.voice_banner.clear()

    def _save_voice(self) -> None:
        if self.entity is None:
            return
        provider = str(self.voice_provider_combo.currentData() or "mock")
        if provider == "elevenlabs" and not self.voice_id_edit.text().strip():
            show_error(
                self,
                "Φωνή",
                "Για ElevenLabs χρειάζεται Voice ID (από το dashboard του ElevenLabs).",
            )
            return
        params = {
            "stability": self.voice_stability.value(),
            "similarity": self.voice_similarity.value(),
            "speed": self.voice_speed.value(),
        }
        updated = self.ctx.repos.characters.update(
            self.entity.id,
            note="Ενημέρωση voice profile",
            voice_provider=provider,
            voice_id=self.voice_id_edit.text().strip(),
            voice_model=self.voice_model_edit.text().strip(),
            voice_language=str(
                self.voice_language_combo.currentData()
                or self.voice_language_combo.currentText()
            ),
            voice_params=params,
        )
        if updated is not None:
            self._load_entity(updated, preserve_view=True)
            self._refresh_list()
            self.voice_banner.show_message("Το voice profile αποθηκεύτηκε.", "success")
            self.ctx.events.notify_entity("character")
