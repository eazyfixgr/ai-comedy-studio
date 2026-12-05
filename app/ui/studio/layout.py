"""Studio widget construction only; no database writes or worker execution."""

from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QSpinBox,
    QTabWidget, QVBoxLayout, QWidget,
)

from app.ui.references_panel import ReferencesPanel
from app.ui.theme import set_button_variant
from app.ui.version_history import VersionHistoryPanel
from app.ui.widgets import (
    AssetGrid, Badge, ImageSettingsBar, InfoBanner, JobProgressPanel,
    RoleChecklist, SectionHeader, make_ghost, make_primary,
)


class StudioLayoutMixin:
    def _build_editor(self) -> QWidget:
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 0, 8, 0)
        layout.setSpacing(14)
        header = QHBoxLayout()
        self.entity_title = QLabel("")
        self.entity_title.setObjectName("heroTitle")
        header.addWidget(self.entity_title)
        self.entity_badge = Badge("", "draft")
        header.addWidget(self.entity_badge)
        header.addStretch(1)
        self.open_folder_button = make_ghost("Φάκελος", self._open_entity_folder)
        header.addWidget(self.open_folder_button)
        self.delete_button = QPushButton("Διαγραφή")
        set_button_variant(self.delete_button, "danger")
        self.delete_button.clicked.connect(self._delete_entity)
        header.addWidget(self.delete_button)
        layout.addLayout(header)
        self.entity_meta = QLabel("")
        self.entity_meta.setObjectName("muted")
        self.entity_meta.setWordWrap(True)
        layout.addWidget(self.entity_meta)
        self.image_bar = ImageSettingsBar(self.ctx)
        self.image_bar.changed.connect(self._refresh_estimates)
        layout.addWidget(self.image_bar)
        self.progress_panel = JobProgressPanel(self.ctx.job_queue)
        layout.addWidget(self.progress_panel)
        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_identity_tab(), "Ταυτότητα")
        self.tabs.addTab(self._build_references_tab(), "References")
        self.tabs.addTab(self._build_history_tab(), "Ιστορικό εκδόσεων")
        for title, widget in self.build_extra_tabs():
            self.tabs.addTab(widget, title)
        layout.addWidget(self.tabs, 1)
        layout.addStretch(1)
        return content

    def _build_identity_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(12)
        layout.addWidget(SectionHeader(
            "Ταυτότητα", "Τα σταθερά χαρακτηριστικά που διατηρεί κάθε AI εικόνα."
        ))
        self.identity_form = self.build_identity_form()
        layout.addWidget(self.identity_form)
        self.identity_banner = InfoBanner()
        layout.addWidget(self.identity_banner)
        row = QHBoxLayout()
        self.save_button = make_primary("Αποθήκευση αλλαγών", self._save_identity)
        self.reset_button = make_ghost("Επαναφορά πεδίων", self._reset_identity_form)
        row.addWidget(self.save_button)
        row.addWidget(self.reset_button)
        row.addStretch(1)
        layout.addLayout(row)
        layout.addWidget(self._divider())
        layout.addWidget(SectionHeader(
            "Master εικόνα", "Μία εικόνα ορίζει την ταυτότητα. Οι παραλλαγές δεν την αντικαθιστούν."
        ))
        self.master_holder = QWidget()
        self.master_layout = QHBoxLayout(self.master_holder)
        self.master_layout.setContentsMargins(0, 0, 0, 0)
        self.master_layout.setSpacing(14)
        layout.addWidget(self.master_holder)
        layout.addWidget(self._divider())
        layout.addWidget(self._build_concept_section())
        layout.addWidget(self._build_candidates_section())
        layout.addStretch(1)
        return tab

    def _build_concept_section(self) -> QWidget:
        section = QWidget()
        layout = QVBoxLayout(section)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(SectionHeader(
            "Παραγωγή concept", "Αν υπάρχει ήδη master, χρησιμοποιείται ως reference."
        ))
        self.idea_edit = QPlainTextEdit()
        self.idea_edit.setFixedHeight(64)
        self.idea_edit.setPlaceholderText("Προαιρετική κατεύθυνση, π.χ. «πιο εκνευρισμένος»…")
        layout.addWidget(self.idea_edit)
        row = QHBoxLayout()
        row.addWidget(QLabel("Πλήθος"))
        self.count_spin = QSpinBox()
        self.count_spin.setRange(1, 4)
        self.count_spin.setValue(2)
        self.count_spin.valueChanged.connect(self._refresh_estimates)
        row.addWidget(self.count_spin)
        self.concept_estimate = QLabel("")
        self.concept_estimate.setObjectName("mono")
        row.addWidget(self.concept_estimate)
        row.addStretch(1)
        self.generate_button = make_primary("Παραγωγή concept", self._generate_concept)
        row.addWidget(self.generate_button)
        layout.addLayout(row)
        self.concept_banner = InfoBanner()
        layout.addWidget(self.concept_banner)
        return section

    def _build_candidates_section(self) -> QWidget:
        self.candidates_section = QWidget()
        layout = QVBoxLayout(self.candidates_section)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(SectionHeader(
            "Υποψήφιες εικόνες", "Διάλεξε μία και όρισέ την ως Master με ρητή έγκριση."
        ))
        row = QHBoxLayout()
        self.clear_candidates_button = make_ghost("Καθαρισμός προτάσεων", self._clear_candidates)
        row.addWidget(self.clear_candidates_button)
        row.addStretch(1)
        self.approve_master_button = make_primary(
            "Έγκριση επιλεγμένης ως Master", self._approve_selected_master
        )
        self.approve_master_button.setEnabled(False)
        row.addWidget(self.approve_master_button)
        layout.addLayout(row)
        self.candidates_banner = InfoBanner()
        layout.addWidget(self.candidates_banner)
        self.candidate_grid = AssetGrid(columns=3)
        layout.addWidget(self.candidate_grid)
        self.candidates_section.hide()
        return self.candidates_section

    def _build_references_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(12)
        header = QHBoxLayout()
        header.addWidget(SectionHeader(
            "Παραγωγή παραλλαγών", "Νέα πλάνα και εκφράσεις με βάση το εγκεκριμένο master."
        ), 1)
        self.import_reference_button = make_ghost("Εισαγωγή εικόνας…", self._import_reference)
        header.addWidget(self.import_reference_button)
        layout.addLayout(header)
        self.variant_hint = InfoBanner()
        layout.addWidget(self.variant_hint)
        self.role_checklist = RoleChecklist(self.roles)
        self.role_checklist.selection_changed.connect(self._refresh_estimates)
        layout.addWidget(self.role_checklist)
        row = QHBoxLayout()
        row.addWidget(QLabel("Ανά είδος"))
        self.variant_count_spin = QSpinBox()
        self.variant_count_spin.setRange(1, 3)
        self.variant_count_spin.valueChanged.connect(self._refresh_estimates)
        row.addWidget(self.variant_count_spin)
        self.variant_estimate = QLabel("")
        self.variant_estimate.setObjectName("mono")
        row.addWidget(self.variant_estimate)
        row.addStretch(1)
        self.variant_generate_button = make_primary("Δημιουργία επιλεγμένων", self._generate_variants)
        self.variant_generate_button.setEnabled(False)
        row.addWidget(self.variant_generate_button)
        layout.addLayout(row)
        self.variant_banner = InfoBanner()
        layout.addWidget(self.variant_banner)
        self.references_panel = ReferencesPanel(self.ctx, self.entity_type, "", self)
        self.references_panel.changed.connect(self._on_references_changed)
        layout.addWidget(self.references_panel)
        layout.addStretch(1)
        return tab

    def _build_history_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.addWidget(SectionHeader(
            "Ιστορικό εκδόσεων", "Επαναφορά πεδίων ταυτότητας χωρίς διαγραφή assets."
        ))
        self.history_panel = VersionHistoryPanel(self.ctx, self.entity_type)
        self.history_panel.restored.connect(self._on_history_restored)
        layout.addWidget(self.history_panel, 1)
        return tab

    @staticmethod
    def _divider() -> QWidget:
        line = QWidget()
        line.setFixedHeight(1)
        line.setStyleSheet("background: #272f40;")
        return line
