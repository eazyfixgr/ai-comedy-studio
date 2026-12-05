"""Settings page: workspace, providers, keys, budgets, diagnostics."""

from __future__ import annotations

import platform
import shutil
import sys

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from app import __version__
from app.ai.providers.registry import provider_label
from app.context import AppContext
from app.core.job_queue import JobCallbacks
from app.core.secrets import SecretStoreError
from app.ui.helpers import (
    confirm,
    format_money,
    open_path,
    show_error,
    show_info,
)
from app.ui.widgets import (
    Badge,
    Card,
    InfoBanner,
    PageHeader,
    SectionHeader,
    make_ghost,
    make_primary,
)
from app.ui.backup_panel import BackupPanel

KINDS = ("llm", "image", "speech", "vision")
KIND_LABELS = {
    "llm": "LLM (σενάρια)",
    "image": "Εικόνες",
    "speech": "Φωνή (TTS)",
    "vision": "Vision / consistency",
}


class SettingsPage(QWidget):
    def __init__(self, ctx: AppContext, parent: QWidget | None = None):
        super().__init__(parent)
        self.ctx = ctx
        self.key_edits: dict[str, QLineEdit] = {}
        self.key_badges: dict[str, Badge] = {}
        self.test_buttons: dict[str, QWidget] = {}
        self.test_labels: dict[str, QLabel] = {}
        self.key_placeholders = {
            "openai": "sk-…",
            "gemini": "AIza…",
            "elevenlabs": "xi-…",
        }
        self.default_combos: dict[str, QComboBox] = {}
        self.default_combo_values: dict[str, str] = {}

        root = QVBoxLayout(self)
        root.setContentsMargins(22, 18, 22, 18)
        root.setSpacing(12)
        root.addWidget(
            PageHeader(
                "Ρυθμίσεις",
                "Workspace, AI providers, όρια κόστους και διαγνωστικά.",
            )
        )
        self.banner = InfoBanner()
        root.addWidget(self.banner)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 0, 8, 8)
        layout.setSpacing(14)
        layout.addWidget(self._build_workspace_card())
        layout.addWidget(BackupPanel(self.ctx))
        layout.addWidget(self._build_providers_card())
        layout.addWidget(self._build_budget_card())
        layout.addWidget(self._build_about_card())
        layout.addStretch(1)
        scroll.setWidget(content)
        root.addWidget(scroll, 1)

        self._refresh_key_badges()
        self._refresh_spend_labels()

    # ---------------------------------------------------------------- workspace
    def _build_workspace_card(self) -> Card:
        card = Card()
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(8)
        layout.addWidget(
            SectionHeader(
                "Workspace",
                "Εκεί αποθηκεύονται η βάση, οι εικόνες και τα μελλοντικά exports. "
                "Οι αλλαγές path ισχύουν μετά από επανεκκίνηση.",
            )
        )
        form = QFormLayout()
        form.setSpacing(6)
        self.workspace_label = QLabel(str(self.ctx.paths.workspace_dir))
        self.workspace_label.setObjectName("muted")
        self.workspace_label.setWordWrap(True)
        form.addRow("Workspace path", self.workspace_label)
        db_label = QLabel(str(self.ctx.paths.database_file))
        db_label.setObjectName("muted")
        db_label.setWordWrap(True)
        form.addRow("Βάση δεδομένων", db_label)
        logs_label = QLabel(str(self.ctx.paths.logs_dir))
        logs_label.setObjectName("muted")
        logs_label.setWordWrap(True)
        form.addRow("Logs", logs_label)
        keyring_label = QLabel(self.ctx.secrets.backend_name)
        keyring_label.setObjectName("muted")
        form.addRow("Keyring backend", keyring_label)
        layout.addLayout(form)
        buttons = QHBoxLayout()
        buttons.addWidget(
            make_ghost(
                "Άνοιγμα workspace", lambda: open_path(self.ctx.paths.workspace_dir)
            )
        )
        buttons.addWidget(
            make_ghost("Φάκελος logs", lambda: open_path(self.ctx.paths.logs_dir))
        )
        buttons.addWidget(make_ghost("Έλεγχος βάσης", self._check_database))
        buttons.addStretch(1)
        buttons.addWidget(make_ghost("Αλλαγή φακέλου…", self._change_workspace))
        layout.addLayout(buttons)
        return card

    def _change_workspace(self) -> None:
        folder = QFileDialog.getExistingDirectory(
            self, "Επιλογή νέου workspace", str(self.ctx.paths.workspace_dir)
        )
        if not folder:
            return
        self.ctx.settings.set("workspace_dir", folder)
        self.workspace_label.setText(folder)
        self.banner.show_message(
            "Το νέο workspace αποθηκεύτηκε. Χρειάζεται επανεκκίνηση της εφαρμογής "
            "για να χρησιμοποιηθεί.",
            "warning",
        )

    def _check_database(self) -> None:
        try:
            result = self.ctx.db.integrity_check()
            if result != "ok":
                raise RuntimeError(f"SQLite integrity_check: {result}")
        except Exception as exc:
            show_error(self, "Έλεγχος βάσης", str(exc))
            return
        show_info(self, "Έλεγχος βάσης", f"SQLite integrity_check: {result}")

    # ---------------------------------------------------------------- providers
    def _build_providers_card(self) -> Card:
        card = Card()
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(12)
        layout.addWidget(
            SectionHeader(
                "AI providers",
                "Τα API keys πάνε στο Windows Credential Manager· ποτέ σε JSON ή στη "
                "βάση. Χωρίς κλειδιά, δούλεψε με Mock providers.",
            )
        )
        defaults = QFormLayout()
        defaults.setSpacing(6)
        for kind in KINDS:
            combo = QComboBox()
            combo.setMinimumWidth(220)
            self.default_combos[kind] = combo
            defaults.addRow(KIND_LABELS[kind], combo)
        self.size_combo = QComboBox()
        for size in ("1024x1024", "1024x1536", "1536x1024"):
            self.size_combo.addItem(size, size)
        defaults.addRow("Προεπιλεγμένο μέγεθος εικόνας", self.size_combo)
        self.quality_combo = QComboBox()
        for quality in ("auto", "low", "medium", "high"):
            self.quality_combo.addItem(quality, quality)
        defaults.addRow("Προεπιλεγμένη ποιότητα", self.quality_combo)
        layout.addLayout(defaults)
        save_defaults = make_primary(
            "Αποθήκευση προεπιλογών", self._save_defaults
        )
        layout.addWidget(save_defaults, 0, Qt.AlignmentFlag.AlignLeft)

        layout.addWidget(self._provider_card(
            "openai",
            "OpenAI",
            "image",
            "Chat + Images (gpt-image-1 με references) + Vision.",
            [
                ("providers.llm.openai_model", "LLM model", "gpt-4o-mini"),
                ("providers.image.openai_model", "Image model", "gpt-image-1"),
                (
                    "providers.llm.vision_openai_model",
                    "Vision model",
                    "gpt-4o-mini",
                ),
            ],
        ))
        layout.addWidget(self._provider_card(
            "gemini",
            "Google Gemini",
            "image",
            "Text, image generation με references και vision validation.",
            [
                ("providers.llm.gemini_model", "LLM model", "gemini-2.0-flash"),
                (
                    "providers.image.gemini_model",
                    "Image model",
                    "gemini-2.5-flash-image",
                ),
                (
                    "providers.llm.vision_gemini_model",
                    "Vision model",
                    "gemini-2.0-flash",
                ),
            ],
        ))
        layout.addWidget(self._provider_card(
            "elevenlabs",
            "ElevenLabs",
            "speech",
            "Text-to-speech με σταθερό voice ID ανά χαρακτήρα.",
            [
                (
                    "providers.speech.elevenlabs_model",
                    "TTS model",
                    "eleven_multilingual_v2",
                ),
                (
                    "providers.speech.elevenlabs_voice_id",
                    "Default voice ID",
                    "",
                ),
            ],
        ))
        self._refresh_default_combos()
        return card

    def _provider_card(
        self,
        provider: str,
        title: str,
        test_kind: str,
        note: str,
        model_fields: list[tuple[str, str, str]],
    ) -> Card:
        card = Card()
        layout = QVBoxLayout(card)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(8)
        header = QHBoxLayout()
        label = QLabel(title)
        label.setObjectName("sectionTitle")
        header.addWidget(label)
        badge = Badge("", "draft")
        self.key_badges[provider] = badge
        header.addWidget(badge)
        header.addStretch(1)
        layout.addLayout(header)
        note_label = QLabel(note)
        note_label.setObjectName("muted")
        note_label.setWordWrap(True)
        layout.addWidget(note_label)

        key_row = QHBoxLayout()
        key_edit = QLineEdit()
        key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        key_edit.setPlaceholderText(self.key_placeholders.get(provider, "API key"))
        self.key_edits[provider] = key_edit
        key_row.addWidget(key_edit, 1)
        key_row.addWidget(
            make_primary(
                "Αποθήκευση κλειδιού",
                lambda _checked=False, p=provider: self._save_key(p),
            )
        )
        key_row.addWidget(
            make_ghost(
                "Διαγραφή",
                lambda _checked=False, p=provider: self._delete_key(p),
            )
        )
        test_button = make_ghost(
            "Έλεγχος σύνδεσης",
            lambda _checked=False, p=provider, k=test_kind, t=title: self._test_provider(
                p, k, t
            ),
        )
        self.test_buttons[provider] = test_button
        key_row.addWidget(test_button)
        layout.addLayout(key_row)

        self.test_labels[provider] = QLabel("")
        self.test_labels[provider].setWordWrap(True)
        self.test_labels[provider].setObjectName("muted")
        layout.addWidget(self.test_labels[provider])

        form = QFormLayout()
        form.setSpacing(6)
        edits: list[tuple[str, QLineEdit]] = []
        for setting_key, label_text, default in model_fields:
            edit = QLineEdit(str(self.ctx.settings.get(setting_key, default)))
            form.addRow(label_text, edit)
            edits.append((setting_key, edit))
        layout.addLayout(form)
        layout.addWidget(
            make_ghost(
                "Αποθήκευση μοντέλων",
                lambda _checked=False, p=provider, e=edits: self._save_models(p, e),
            ),
            0,
            Qt.AlignmentFlag.AlignLeft,
        )
        return card

    def _refresh_key_badges(self) -> None:
        for provider, badge in self.key_badges.items():
            has_key = self.ctx.secrets.has_api_key(provider)
            badge.set_state(
                "Αποθηκευμένο κλειδί" if has_key else "Χωρίς key",
                "approved" if has_key else "draft",
            )
            edit = self.key_edits.get(provider)
            if edit is not None:
                label = provider_label(provider)
                edit.setPlaceholderText(
                    "•••• αποθηκευμένο κλειδί — γράψε νέο για αλλαγή"
                    if has_key
                    else self.key_placeholders.get(provider, f"{label} API key")
                )

    def _save_key(self, provider: str) -> None:
        edit = self.key_edits[provider]
        value = edit.text().strip()
        if not value:
            show_error(
                self,
                "API key",
                "Γράψε πρώτα το κλειδί στο πεδίο. Για διαγραφή χρησιμοποίησε το "
                "κουμπί «Διαγραφή».",
            )
            return
        try:
            self.ctx.secrets.set_api_key(provider, value)
        except SecretStoreError as exc:
            show_error(self, "API key", str(exc))
            return
        edit.clear()
        self.ctx.reload_providers()
        self._refresh_key_badges()
        self._refresh_default_combos()
        self.banner.show_message(
            f"Το κλειδί {provider_label(provider)} αποθηκεύτηκε με ασφάλεια.",
            "success",
        )
        self.ctx.events.settings_changed.emit()

    def _delete_key(self, provider: str) -> None:
        if not confirm(
            self,
            "Διαγραφή κλειδιού",
            f"Να διαγραφεί το αποθηκευμένο κλειδί {provider_label(provider)};",
            dangerous=True,
        ):
            return
        try:
            self.ctx.secrets.delete_api_key(provider)
        except SecretStoreError as exc:
            show_error(self, "Διαγραφή κλειδιού", str(exc))
            return
        self.ctx.reload_providers()
        self._refresh_key_badges()
        self._refresh_default_combos()
        self.key_edits[provider].clear()
        self.banner.show_message("Το κλειδί διαγράφηκε.", "warning")
        self.ctx.events.settings_changed.emit()

    def _test_provider(self, provider: str, kind: str, title: str) -> None:
        key_override = self.key_edits[provider].text().strip() or None
        try:
            instance = self.ctx.create_provider(kind, provider, key_override)
        except Exception as exc:
            show_error(self, "Έλεγχος σύνδεσης", str(exc))
            return
        label = self.test_labels[provider]
        label.setText(f"Έλεγχος σύνδεσης με {title}…")
        label.setStyleSheet("color: #ffc857;")
        button = self.test_buttons[provider]
        button.setEnabled(False)
        callbacks = JobCallbacks(
            on_finished=lambda result, p=provider, t=title: self._test_finished(
                p, t, True, str(result)
            ),
            on_failed=lambda message, p=provider, t=title: self._test_finished(
                p, t, False, message
            ),
        )
        self.ctx.job_queue.submit(
            "provider.test",
            f"Test connection · {title}",
            lambda _job_ctx: instance.test_connection(),
            provider=provider,
            callbacks=callbacks,
        )

    def _test_finished(
        self, provider: str, title: str, success: bool, message: str
    ) -> None:
        label = self.test_labels[provider]
        button = self.test_buttons[provider]
        button.setEnabled(True)
        label.setText(message)
        label.setStyleSheet("color: #3ecf8e;" if success else "color: #ff5c6c;")

    def _save_models(self, provider: str, edits: list[tuple[str, QLineEdit]]) -> None:
        for setting_key, edit in edits:
            self.ctx.settings.set(setting_key, edit.text().strip(), save=False)
        self.ctx.settings.save()
        self.ctx.reload_providers()
        self._refresh_default_combos()
        self.ctx.events.settings_changed.emit()
        self.banner.show_message(
            f"Τα μοντέλα του {provider_label(provider)} αποθηκεύτηκαν.", "success"
        )

    def _refresh_default_combos(self) -> None:
        for kind in KINDS:
            combo = self.default_combos.get(kind)
            if combo is None:
                continue
            current = self.ctx.registry.default_name(kind)
            availability = self.ctx.registry.availability(kind)
            combo.blockSignals(True)
            combo.clear()
            for name in self.ctx.registry.names(kind):
                suffix = "" if availability.get(name) else " — χωρίς key"
                combo.addItem(provider_label(name) + suffix, name)
            index = combo.findData(current)
            combo.setCurrentIndex(index if index >= 0 else 0)
            combo.blockSignals(False)
        index = self.size_combo.findData(
            str(self.ctx.settings.get("providers.image.size", "1024x1024"))
        )
        self.size_combo.setCurrentIndex(index if index >= 0 else 0)
        index = self.quality_combo.findData(
            str(self.ctx.settings.get("providers.image.quality", "medium"))
        )
        self.quality_combo.setCurrentIndex(index if index >= 0 else 0)

    def _save_defaults(self) -> None:
        for kind, combo in self.default_combos.items():
            self.ctx.settings.set(
                f"providers.{kind}.default", combo.currentData(), save=False
            )
        self.ctx.settings.set(
            "providers.image.size", self.size_combo.currentData(), save=False
        )
        self.ctx.settings.set(
            "providers.image.quality", self.quality_combo.currentData(), save=False
        )
        self.ctx.settings.save()
        self.ctx.reload_providers()
        self.ctx.events.settings_changed.emit()
        self.banner.show_message("Οι προεπιλογές αποθηκεύτηκαν.", "success")

    # ---------------------------------------------------------------- budget
    def _build_budget_card(self) -> Card:
        card = Card()
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(8)
        layout.addWidget(
            SectionHeader(
                "Έλεγχος κόστους",
                "Τα ποσά είναι εκτιμήσεις. Η εφαρμογή μπλοκάρει νέες παραγωγές "
                "όταν ξεπερνιέται το όριο.",
            )
        )
        form = QFormLayout()
        form.setSpacing(6)
        self.daily_spin = QDoubleSpinBox()
        self.daily_spin.setRange(0.0, 1000.0)
        self.daily_spin.setDecimals(2)
        self.daily_spin.setPrefix("$ ")
        self.daily_spin.setValue(float(self.ctx.settings.get("budget.daily_usd", 5.0)))
        form.addRow("Ημερήσιο budget", self.daily_spin)
        self.monthly_spin = QDoubleSpinBox()
        self.monthly_spin.setRange(0.0, 10000.0)
        self.monthly_spin.setDecimals(2)
        self.monthly_spin.setPrefix("$ ")
        self.monthly_spin.setValue(
            float(self.ctx.settings.get("budget.monthly_usd", 50.0))
        )
        form.addRow("Μηνιαίο budget", self.monthly_spin)
        self.confirm_spin = QDoubleSpinBox()
        self.confirm_spin.setRange(0.0, 1000.0)
        self.confirm_spin.setDecimals(2)
        self.confirm_spin.setPrefix("$ ")
        self.confirm_spin.setValue(
            float(self.ctx.settings.get("budget.confirm_batch_over_usd", 1.0))
        )
        form.addRow("Επιβεβαίωση πάνω από", self.confirm_spin)
        layout.addLayout(form)
        self.spend_label = QLabel("")
        self.spend_label.setObjectName("muted")
        layout.addWidget(self.spend_label)
        layout.addWidget(
            make_primary("Αποθήκευση ορίων", self._save_budget),
            0,
            Qt.AlignmentFlag.AlignLeft,
        )
        return card

    def _refresh_spend_labels(self) -> None:
        try:
            today = self.ctx.repos.usage.spent_today()
            month = self.ctx.repos.usage.spent_this_month()
        except Exception as exc:
            self.spend_label.setText("Το κόστος δεν ήταν δυνατό να ανακτηθεί.")
            show_error(self, "Ανάκτηση κόστους", str(exc))
            return
        self.spend_label.setText(
            f"Καταγεγραμμένο κόστος: σήμερα {format_money(today)} · "
            f"μήνας {format_money(month)} (εκτιμήσεις providers)."
        )

    def _save_budget(self) -> None:
        self.ctx.settings.set("budget.daily_usd", self.daily_spin.value(), save=False)
        self.ctx.settings.set(
            "budget.monthly_usd", self.monthly_spin.value(), save=False
        )
        self.ctx.settings.set(
            "budget.confirm_batch_over_usd", self.confirm_spin.value(), save=False
        )
        self.ctx.settings.save()
        self.banner.show_message("Τα όρια κόστους αποθηκεύτηκαν.", "success")

    # ---------------------------------------------------------------- about
    def _build_about_card(self) -> Card:
        card = Card()
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(8)
        layout.addWidget(
            SectionHeader(
                "Σχετικά & διαγνωστικά",
                "Βιβλιοθήκη κόσμου, Image Studio, references και ασφαλείς εργασίες.",
            )
        )
        ffmpeg_path = shutil.which("ffmpeg") or "Δεν βρέθηκε (χρειάζεται για export)"
        rows = [
            ("Έκδοση εφαρμογής", __version__),
            ("Python", sys.version.split()[0]),
            ("PySide6", self._qt_version()),
            ("Πλατφόρμα", platform.platform()),
            ("FFmpeg", ffmpeg_path),
            ("Keyring", self.ctx.secrets.backend_name),
        ]
        form = QFormLayout()
        form.setSpacing(4)
        for label, value in rows:
            value_label = QLabel(value)
            value_label.setObjectName("muted")
            value_label.setWordWrap(True)
            form.addRow(label, value_label)
        layout.addLayout(form)
        note = QLabel(
            "Τα επόμενα milestones: AI Director, Voice Studio, timeline/μοντάζ και "
            "FFmpeg export. Οι τιμές κόστους και τα consistency scores είναι "
            "εκτιμήσεις και χρειάζονται βαθμονόμηση. Κανένα AI αποτέλεσμα δεν "
            "αντικαθιστά αυτόματα εγκεκριμένο asset."
        )
        note.setObjectName("muted")
        note.setWordWrap(True)
        layout.addWidget(note)
        buttons = QHBoxLayout()
        buttons.addWidget(
            make_ghost("Άνοιγμα logs", lambda: open_path(self.ctx.paths.logs_dir))
        )
        buttons.addWidget(
            make_ghost(
                "Άνοιγμα exports", lambda: open_path(self.ctx.paths.exports_dir)
            )
        )
        buttons.addStretch(1)
        layout.addLayout(buttons)
        return card

    @staticmethod
    def _qt_version() -> str:
        try:
            import PySide6

            return PySide6.__version__
        except Exception:
            return "—"

    # ---------------------------------------------------------------- lifecycle
    def on_show(self) -> None:
        self._refresh_key_badges()
        self._refresh_default_combos()
        self._refresh_spend_labels()
