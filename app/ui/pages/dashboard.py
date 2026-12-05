"""Dashboard page."""

from __future__ import annotations

from PySide6.QtCore import Qt, Slot
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.context import AppContext
from app.ui.dialogs import NewSeriesDialog
from app.ui.helpers import (
    confirm,
    count_label,
    format_dt,
    format_money,
    show_error,
    show_info,
    status_label,
)
from app.ui.theme import set_button_variant
from app.ui.widgets import (
    Badge,
    Card,
    EmptyState,
    PageHeader,
    SectionHeader,
    make_ghost,
    make_primary,
    provider_chips,
    stat_card,
    InfoBanner,
)

STATUS_COLORS = {
    "succeeded": "#3ecf8e",
    "failed": "#ff5c6c",
    "running": "#82b4ff",
    "queued": "#aeb7c9",
    "cancelled": "#aeb7c9",
    "interrupted": "#ffc857",
}


class DashboardPage(QWidget):
    def __init__(self, ctx: AppContext, parent: QWidget | None = None):
        super().__init__(parent)
        self.ctx = ctx
        root = QVBoxLayout(self)
        root.setContentsMargins(22, 18, 22, 18)
        root.setSpacing(14)

        demo_button = make_ghost("Φόρτωση δείγματος", self._seed_demo)
        new_button = make_primary("Νέα σειρά", self._new_series)
        root.addWidget(
            PageHeader(
                "Πίνακας ελέγχου",
                "Ο κόσμος της σειράς, οι εργασίες παραγωγής και το κόστος σε μία εικόνα.",
                actions=[demo_button, new_button],
            )
        )

        if ctx.interrupted_jobs:
            recovered = InfoBanner()
            recovered.show_message(
                f"Βρέθηκαν {ctx.interrupted_jobs} διακοπείσες εργασίες. "
                "Άνοιξε τη «Διαχείριση εργασιών» για ελεγχόμενη συνέχεια.", "warning",
            )
            root.addWidget(recovered)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 0, 8, 8)
        layout.setSpacing(16)

        self.stats_row = QHBoxLayout()
        self.stats_row.setSpacing(12)
        layout.addLayout(self.stats_row)

        self.series_holder = QWidget()
        self.series_layout = QVBoxLayout(self.series_holder)
        self.series_layout.setContentsMargins(0, 0, 0, 0)
        self.series_layout.setSpacing(10)
        series_card = Card()
        series_card_layout = QVBoxLayout(series_card)
        series_card_layout.setContentsMargins(16, 14, 16, 14)
        series_card_layout.setSpacing(10)
        series_card_layout.addWidget(
            SectionHeader(
                "Οι σειρές σου",
                "Άνοιξε μια σειρά για να διαχειριστείς επεισόδια ή να πας στους "
                "χαρακτήρες και τις τοποθεσίες της.",
            )
        )
        series_card_layout.addWidget(self.series_holder)
        self.empty_series = EmptyState(
            "Ξεκίνα την πρώτη σου σειρά",
            "Δημιούργησε τον κόσμο μία φορά και επαναχρησιμοποίησέ τον σε κάθε "
            "επεισόδιο. Μπορείς να φορτώσεις και το έτοιμο δείγμα Bob & Anna.",
            "Δημιουργία σειράς",
        )
        self.empty_series.action_clicked.connect(self._new_series)
        series_card_layout.addWidget(self.empty_series)
        layout.addWidget(series_card)

        bottom_row = QHBoxLayout()
        bottom_row.setSpacing(12)

        activity_card = Card()
        activity_layout = QVBoxLayout(activity_card)
        activity_layout.setContentsMargins(16, 14, 16, 14)
        activity_layout.setSpacing(8)
        activity_layout.addWidget(
            SectionHeader(
                "Πρόσφατες εργασίες",
                "Η ουρά παραγωγής εκτελεί μία εργασία τη φορά, χωρίς να παγώνει το UI.",
                actions=[make_ghost("Διαχείριση εργασιών…", self._open_jobs)],
            )
        )
        self.jobs_table = QTableWidget(0, 4)
        self.jobs_table.setHorizontalHeaderLabels(
            ["Εργασία", "Κατάσταση", "Κόστος", "Χρόνος"]
        )
        self.jobs_table.verticalHeader().setVisible(False)
        self.jobs_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.jobs_table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        self.jobs_table.horizontalHeader().setStretchLastSection(True)
        self.jobs_table.setColumnWidth(0, 230)
        self.jobs_table.setColumnWidth(1, 110)
        self.jobs_table.setColumnWidth(2, 80)
        self.jobs_table.setMinimumHeight(230)
        activity_layout.addWidget(self.jobs_table)
        bottom_row.addWidget(activity_card, 3)

        providers_card = Card()
        providers_layout = QVBoxLayout(providers_card)
        providers_layout.setContentsMargins(16, 14, 16, 14)
        providers_layout.setSpacing(10)
        providers_layout.addWidget(
            SectionHeader(
                "AI providers",
                "Τα κλειδιά αποθηκεύονται στο Windows Credential Manager.",
            )
        )
        self.providers_holder = QWidget()
        self.providers_layout = QVBoxLayout(self.providers_holder)
        self.providers_layout.setContentsMargins(0, 0, 0, 0)
        self.providers_layout.setSpacing(6)
        providers_layout.addWidget(self.providers_holder)
        settings_button = make_ghost("Ρυθμίσεις providers", self._open_settings)
        providers_layout.addWidget(settings_button)
        providers_layout.addStretch(1)
        bottom_row.addWidget(providers_card, 2)
        layout.addLayout(bottom_row)

        layout.addStretch(1)
        scroll.setWidget(content)
        root.addWidget(scroll, 1)

        for signal in (
            ctx.events.series_changed,
            ctx.events.characters_changed,
            ctx.events.locations_changed,
            ctx.events.props_changed,
            ctx.events.jobs_changed,
            ctx.events.settings_changed,
        ):
            signal.connect(self.refresh)
        ctx.job_queue.queue_changed.connect(self.refresh, Qt.ConnectionType.QueuedConnection)

        self.refresh()

    # ---------------------------------------------------------------- refresh
    @Slot()
    def refresh(self) -> None:
        self._refresh_stats()
        self._refresh_series()
        self._refresh_jobs()
        self._refresh_providers()

    def _refresh_stats(self) -> None:
        while self.stats_row.count():
            item = self.stats_row.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        series_count = self.ctx.repos.series.total_count()
        characters = len(self.ctx.repos.characters.list())
        locations = len(self.ctx.repos.locations.list())
        props = len(self.ctx.repos.props.list())
        spent_today = self.ctx.repos.usage.spent_today()
        cards = [
            stat_card("Σειρές", str(series_count)),
            stat_card("Χαρακτήρες", str(characters)),
            stat_card("Τοποθεσίες", str(locations)),
            stat_card("Αντικείμενα", str(props)),
            stat_card("Κόστος σήμερα", format_money(spent_today), "εκτίμηση"),
        ]
        for card in cards:
            self.stats_row.addWidget(card, 1)

    def _refresh_series(self) -> None:
        while self.series_layout.count():
            item = self.series_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        series_list = self.ctx.repos.series.list()[:6]
        self.empty_series.setVisible(not series_list)
        for series in series_list:
            stats = self.ctx.repos.series.stats(series.id)
            row = Card()
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(14, 12, 14, 12)
            row_layout.setSpacing(12)
            text_column = QVBoxLayout()
            text_column.setSpacing(3)
            name = QLabel(series.name)
            name.setObjectName("sectionTitle")
            text_column.addWidget(name)
            description = QLabel(
                series.description or "Χωρίς περιγραφή — πρόσθεσε ύφος και τύπο χιούμορ."
            )
            description.setObjectName("muted")
            description.setWordWrap(True)
            text_column.addWidget(description)
            badges = QHBoxLayout()
            badges.setSpacing(6)
            badges.addWidget(
                Badge(
                    count_label(
                        stats["characters"], "χαρακτήρας", "χαρακτήρες"
                    ),
                    "draft",
                )
            )
            badges.addWidget(
                Badge(
                    count_label(stats["episodes"], "επεισόδιο", "επεισόδια"),
                    "draft",
                )
            )
            badges.addWidget(Badge(series.language.upper(), "draft"))
            badges.addStretch(1)
            text_column.addLayout(badges)
            row_layout.addLayout(text_column, 1)
            open_button = QPushButton("Άνοιγμα")
            set_button_variant(open_button, "primary")
            open_button.clicked.connect(
                lambda _checked=False, series_id=series.id: self._open_series(
                    series_id
                )
            )
            row_layout.addWidget(open_button)
            self.series_layout.addWidget(row)

    def _refresh_jobs(self) -> None:
        jobs = self.ctx.repos.jobs.list_recent(limit=8)
        self.jobs_table.setRowCount(0)
        for row, job in enumerate(jobs):
            self.jobs_table.insertRow(row)
            title_item = QTableWidgetItem(job.title or job.job_type)
            title_item.setToolTip(job.error or job.job_type)
            self.jobs_table.setItem(row, 0, title_item)
            status_item = QTableWidgetItem(status_label(job.status))
            color = STATUS_COLORS.get(job.status)
            if color:
                status_item.setForeground(QColor(color))
            self.jobs_table.setItem(row, 1, status_item)
            self.jobs_table.setItem(
                row, 2, QTableWidgetItem(format_money(job.cost_usd))
            )
            self.jobs_table.setItem(
                row, 3, QTableWidgetItem(format_dt(job.created_at))
            )
        if not jobs:
            self.jobs_table.setRowCount(1)
            hint = QTableWidgetItem("Καμία εργασία ακόμη.")
            hint.setFlags(Qt.ItemFlag.NoItemFlags)
            self.jobs_table.setItem(0, 0, hint)
            self.jobs_table.setSpan(0, 0, 1, 4)

    def _refresh_providers(self) -> None:
        while self.providers_layout.count():
            item = self.providers_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        self.providers_layout.addWidget(provider_chips(self.ctx))
        note = QLabel(
            "Χωρίς API keys το στούντιο λειτουργεί με Mock providers (offline)."
        )
        note.setObjectName("muted")
        note.setWordWrap(True)
        self.providers_layout.addWidget(note)

    # ---------------------------------------------------------------- actions
    def _new_series(self) -> None:
        dialog = NewSeriesDialog(self)
        if dialog.exec() != dialog.DialogCode.Accepted:
            return
        name, description = dialog.values()
        if not name:
            show_error(self, "Νέα σειρά", "Το όνομα είναι υποχρεωτικό.")
            return
        series = self.ctx.repos.series.create(name=name, description=description)
        self.ctx.active_series_id = series.id
        self.ctx.events.notify_entity("series")
        self.refresh()
        self.ctx.events.navigate_requested.emit("series")

    def _open_series(self, series_id: str) -> None:
        self.ctx.active_series_id = series_id
        self.ctx.events.navigate_requested.emit("series")

    def _open_settings(self) -> None:
        self.ctx.events.navigate_requested.emit("settings")

    def _open_jobs(self) -> None:
        from app.ui.jobs_dialog import JobsDialog

        self.jobs_dialog = JobsDialog(self.ctx, self)
        self.jobs_dialog.open()

    def _seed_demo(self) -> None:
        existing = [s for s in self.ctx.repos.series.list() if s.name == "Bob & Anna"]
        if existing:
            show_info(
                self,
                "Δείγμα",
                "Η σειρά Bob & Anna υπάρχει ήδη. Άνοιξε την από τη λίστα.",
            )
            return
        if not confirm(
            self,
            "Φόρτωση δείγματος",
            "Θα δημιουργηθεί η σειρά Bob & Anna με δύο χαρακτήρες, το μπλε "
            "αυτοκίνητο και ένα καπέλο. Δεν θα κληθεί κανένα API.",
        ):
            return
        series = self.ctx.repos.series.create(
            name="Bob & Anna",
            description=(
                "Κωμική σειρά με τον εκνευρισμένο Bob και την αισιόδοξη Anna, "
                "σε σύντομα επεισόδια μέσα και γύρω από το μπλε αυτοκίνητο."
            ),
            style_prompt=(
                "Low-poly 3D cartoon, soft rounded shapes, bright natural daylight, "
                "clean backgrounds, expressive faces."
            ),
            language="el",
            humor_type="Ξηρό χιούμορ, ατάκες με διπλή ανάγνωση, μικρές παρεξηγήσεις.",
            target_episode_seconds=45,
            color_palette="πορτοκαλί, μπλε, μπεζ, λευκό",
        )
        self.ctx.repos.characters.create(
            name="Bob",
            series_id=series.id,
            description=(
                "Φαλακρός cartoon άντρας 40 ετών, στρογγυλό κεφάλι, μαύρα φρύδια, "
                "μόνιμα λίγο εκνευρισμένος, λιτή έκφραση."
            ),
            default_outfit="Πορτοκαλί μπλούζα, μαύρο παντελόνι, καφέ παπούτσια",
            style_rules="Low-poly 3D cartoon. Ίδιες αναλογίες σε κάθε πλάνο.",
            locked_attributes=["φαλακρό κεφάλι", "πορτοκαλί μπλούζα", "μαύρα φρύδια"],
            forbidden_changes=["όχι γυαλιά", "όχι αλλαγή χρώματος μπλούζας"],
        )
        self.ctx.repos.characters.create(
            name="Anna",
            series_id=series.id,
            description=(
                "Αισιόδοξη cartoon γυναίκα 35 ετών, καστανά μαλλιά σε αλογοουρά, "
                "στρογγυλά μάτια, συχνά χαμογελάει."
            ),
            default_outfit="Μπλε ζακέτα, μπεζ παντελόνι, λευκά sneakers",
            style_rules="Low-poly 3D cartoon. Ίδιες αναλογίες σε κάθε πλάνο.",
            locked_attributes=["αλογοουρά", "μπλε ζακέτα"],
            forbidden_changes=["όχι αλλαγή χρώματος ζακέτας"],
        )
        self.ctx.repos.locations.create(
            name="Μπλε αυτοκίνητο",
            series_id=series.id,
            description=(
                "Παλιό μπλε οικογενειακό αυτοκίνητο με στρογγυλεμένες γωνίες, "
                "γκρι καθίσματα και τιμόνι αριστερά."
            ),
            location_type="car",
            style_rules="Low-poly 3D cartoon, σταθερός φωτισμός ημέρας.",
            locked_attributes=["μπλε αμάξωμα", "τιμόνι αριστερά", "γκρι καθίσματα"],
            forbidden_changes=["όχι αλλαγή χρώματος", "όχι νέα αντικείμενα στο ταμπλό"],
        )
        self.ctx.repos.props.create(
            name="Κόκκινο καπέλο",
            series_id=series.id,
            description="Παλιό κόκκινο καπέλο ψαρά με μικρή φούντα.",
            prop_type="clothing",
            locked_attributes=["κόκκινο χρώμα", "μικρή φούντα"],
            forbidden_changes=["όχι λογότυπα"],
        )
        self.ctx.repos.episodes.create(
            series.id,
            "Ο σκύλος με το καπέλο",
            "Ο Bob και η Anna βλέπουν έναν σκύλο με καπέλο και διαφωνούν για το τι σημαίνει.",
            language="el",
        )
        self.ctx.active_series_id = series.id
        self.ctx.events.notify_entity("character")
        self.ctx.events.notify_entity("location")
        self.ctx.events.notify_entity("prop")
        self.ctx.events.series_changed.emit()
        self.refresh()
        show_info(
            self,
            "Δείγμα έτοιμο",
            "Η σειρά Bob & Anna δημιουργήθηκε. Άνοιξε τους Χαρακτήρες για να "
            "παράγεις τις πρώτες master εικόνες με Mock provider.",
        )

    def on_show(self) -> None:
        self.refresh()
