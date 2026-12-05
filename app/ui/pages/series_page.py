"""Series Manager page."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QSplitter,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.context import AppContext
from app.database.models import Series
from app.ui.dialogs import NewEpisodeDialog, NewSeriesDialog
from app.ui.entity_list import EntityItem
from app.ui.helpers import (
    confirm,
    count_label,
    format_dt,
    show_error,
    short_id,
    status_label,
)
from app.ui.theme import set_button_variant
from app.ui.widgets import (
    Badge,
    Card,
    EmptyState,
    InfoBanner,
    PageHeader,
    SectionHeader,
    make_primary,
    stat_card,
)


class SeriesPage(QWidget):
    def __init__(self, ctx: AppContext, parent: QWidget | None = None):
        super().__init__(parent)
        self.ctx = ctx
        self.current: Series | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(22, 18, 22, 18)
        root.setSpacing(14)
        new_button = make_primary("Νέα σειρά", self._new_series)
        root.addWidget(
            PageHeader(
                "Σειρές",
                "Το μόνιμο σύμπαν της σειράς: ύφος, χαρακτήρες, τοποθεσίες, φωνές "
                "και επεισόδια.",
                actions=[new_button],
            )
        )

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setChildrenCollapsible(False)

        list_card = Card()
        list_layout = QVBoxLayout(list_card)
        list_layout.setContentsMargins(12, 12, 12, 12)
        list_layout.setSpacing(8)
        list_layout.addWidget(SectionHeader("Οι σειρές σου"))
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Αναζήτηση σειράς…")
        self.search_edit.textChanged.connect(
            lambda _text: self._refresh_series_list()
        )
        list_layout.addWidget(self.search_edit)
        self.series_list = QListWidget()
        self.series_list.currentItemChanged.connect(self._on_list_selection)
        list_layout.addWidget(self.series_list, 1)
        self.list_hint = QLabel("Δεν υπάρχουν σειρές ακόμη.")
        self.list_hint.setObjectName("muted")
        self.list_hint.setWordWrap(True)
        list_layout.addWidget(self.list_hint)
        splitter.addWidget(list_card)

        self.stack = QStackedWidget()
        self.empty_state = EmptyState(
            "Καμία σειρά ακόμη",
            "Ξεκίνα δημιουργώντας τη σειρά σου. Μετά πρόσθεσε χαρακτήρες, "
            "τοποθεσίες και αντικείμενα.",
            "Δημιουργία σειράς",
        )
        self.empty_state.action_clicked.connect(self._new_series)
        self.stack.addWidget(self.empty_state)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setWidget(self._build_editor())
        self.stack.addWidget(self.scroll)
        splitter.addWidget(self.stack)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([300, 1000])
        root.addWidget(splitter, 1)

        self.ctx.events.series_changed.connect(self._on_external_series_change)
        self._refresh_series_list()

    # ---------------------------------------------------------------- editor
    def _build_editor(self) -> QWidget:
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 0, 8, 0)
        layout.setSpacing(14)

        header_row = QHBoxLayout()
        self.title_label = QLabel("")
        self.title_label.setObjectName("heroTitle")
        header_row.addWidget(self.title_label)
        self.episodes_badge = Badge("", "draft")
        header_row.addWidget(self.episodes_badge)
        header_row.addStretch(1)
        self.delete_button = QPushButton("Διαγραφή σειράς")
        set_button_variant(self.delete_button, "danger")
        self.delete_button.clicked.connect(self._delete_series)
        header_row.addWidget(self.delete_button)
        layout.addLayout(header_row)

        self.meta_label = QLabel("")
        self.meta_label.setObjectName("muted")
        self.meta_label.setWordWrap(True)
        layout.addWidget(self.meta_label)

        self.banner = InfoBanner()
        layout.addWidget(self.banner)

        form_card = Card()
        form_layout = QVBoxLayout(form_card)
        form_layout.setContentsMargins(16, 14, 16, 14)
        form_layout.setSpacing(10)
        form_layout.addWidget(
            SectionHeader(
                "Ταυτότητα σειράς",
                "Τα πεδία αυτά τροφοδοτούν όλα τα prompts της σειράς.",
            )
        )
        form = QFormLayout()
        form.setSpacing(8)
        self.name_edit = QLineEdit()
        self.description_edit = QPlainTextEdit()
        self.description_edit.setFixedHeight(70)
        self.style_edit = QPlainTextEdit()
        self.style_edit.setFixedHeight(70)
        self.style_edit.setPlaceholderText(
            "π.χ. Low-poly 3D cartoon, φωτεινά χρώματα, καθαρή γεωμετρία…"
        )
        self.palette_edit = QLineEdit()
        self.palette_edit.setPlaceholderText("π.χ. πορτοκαλί, μπλε, μπεζ, λευκό")
        self.language_combo = QComboBox()
        self.language_combo.setEditable(True)
        self.language_combo.addItem("Ελληνικά", "el")
        self.language_combo.addItem("Αγγλικά", "en")
        self.humor_edit = QLineEdit()
        self.humor_edit.setPlaceholderText(
            "π.χ. ξηρό χιούμορ, παρεξηγήσεις, σύντομες ατάκες"
        )
        self.duration_spin = QSpinBox()
        self.duration_spin.setRange(10, 600)
        self.duration_spin.setSuffix(" δευτ.")
        form.addRow("Όνομα", self.name_edit)
        form.addRow("Περιγραφή", self.description_edit)
        form.addRow("Οπτικό ύφος", self.style_edit)
        form.addRow("Χρωματική παλέτα", self.palette_edit)
        form.addRow("Γλώσσα", self.language_combo)
        form.addRow("Τύπος χιούμορ", self.humor_edit)
        form.addRow("Στόχος διάρκειας", self.duration_spin)
        form_layout.addLayout(form)
        save_row = QHBoxLayout()
        save_row.addWidget(make_primary("Αποθήκευση σειράς", self._save_series))
        save_row.addStretch(1)
        form_layout.addLayout(save_row)
        layout.addWidget(form_card)

        self.stats_card = Card()
        self.stats_layout = QHBoxLayout(self.stats_card)
        self.stats_layout.setContentsMargins(14, 12, 14, 12)
        self.stats_layout.setSpacing(12)
        layout.addWidget(self.stats_card)

        shortcuts = Card()
        shortcuts_layout = QHBoxLayout(shortcuts)
        shortcuts_layout.setContentsMargins(14, 10, 14, 10)
        shortcuts_layout.setSpacing(8)
        shortcuts_layout.addWidget(QLabel("Μετάβαση σε:"))
        for label, page_key in (
            ("Χαρακτήρες", "characters"),
            ("Τοποθεσίες", "locations"),
            ("Αντικείμενα", "props"),
        ):
            button = QPushButton(label)
            set_button_variant(button, "chip")
            button.clicked.connect(
                lambda _checked=False, key=page_key: self._navigate_children(key)
            )
            shortcuts_layout.addWidget(button)
        shortcuts_layout.addStretch(1)
        layout.addWidget(shortcuts)

        episodes_card = Card()
        episodes_layout = QVBoxLayout(episodes_card)
        episodes_layout.setContentsMargins(16, 14, 16, 14)
        episodes_layout.setSpacing(10)
        episodes_header = QHBoxLayout()
        episodes_header.addWidget(
            SectionHeader(
                "Επεισόδια",
                "Τα επεισόδια αποθηκεύονται από τώρα· σενάριο και storyboard "
                "έρχονται στο AI Director.",
            ),
            1,
        )
        episodes_header.addWidget(
            make_primary("Νέο επεισόδιο", self._new_episode)
        )
        episodes_layout.addLayout(episodes_header)
        self.episodes_table = QTableWidget(0, 5)
        self.episodes_table.setHorizontalHeaderLabels(
            ["#", "Τίτλος", "Ιδέα", "Κατάσταση", ""]
        )
        self.episodes_table.verticalHeader().setVisible(False)
        self.episodes_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.episodes_table.setSelectionMode(
            QTableWidget.SelectionMode.NoSelection
        )
        self.episodes_table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.ResizeToContents
        )
        self.episodes_table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.Stretch
        )
        self.episodes_table.horizontalHeader().setSectionResizeMode(
            2, QHeaderView.ResizeMode.Stretch
        )
        self.episodes_table.horizontalHeader().setSectionResizeMode(
            3, QHeaderView.ResizeMode.ResizeToContents
        )
        self.episodes_table.horizontalHeader().setSectionResizeMode(
            4, QHeaderView.ResizeMode.ResizeToContents
        )
        self.episodes_table.setMinimumHeight(160)
        episodes_layout.addWidget(self.episodes_table)
        self.episodes_hint = QLabel("Κανένα επεισόδιο ακόμη.")
        self.episodes_hint.setObjectName("muted")
        episodes_layout.addWidget(self.episodes_hint)
        layout.addWidget(episodes_card)
        layout.addStretch(1)
        return content

    # ---------------------------------------------------------------- data
    def _refresh_series_list(self, select_id: str | None = None) -> None:
        search = self.search_edit.text().strip()
        series_list = self.ctx.repos.series.list(search)
        current_id = select_id or (self.current.id if self.current else "")
        self.series_list.blockSignals(True)
        self.series_list.clear()
        for series in series_list:
            stats = self.ctx.repos.series.stats(series.id)
            item = QListWidgetItem()
            item.setData(Qt.ItemDataRole.UserRole, series.id)
            item.setSizeHint(QSize(200, 52))
            self.series_list.addItem(item)
            self.series_list.setItemWidget(
                item,
                EntityItem(
                    series.name,
                    f"{count_label(stats['characters'], 'χαρακτήρας', 'χαρακτήρες')} · "
                    f"{count_label(stats['episodes'], 'επεισόδιο', 'επεισόδια')}",
                ),
            )
            if series.id == current_id:
                self.series_list.setCurrentItem(item)
        self.series_list.blockSignals(False)
        self.list_hint.setVisible(not series_list)

        target = current_id
        if target and not self._list_contains(target):
            target = ""
        if not target and series_list:
            first_id = series_list[0].id
            for row in range(self.series_list.count()):
                item = self.series_list.item(row)
                if str(item.data(Qt.ItemDataRole.UserRole)) == first_id:
                    self.series_list.setCurrentItem(item)
                    target = first_id
                    break
        if target:
            self._select_series(target, force=select_id is not None)
        elif not series_list:
            self.current = None
            self.stack.setCurrentWidget(self.empty_state)

    def _list_contains(self, series_id: str) -> bool:
        for row in range(self.series_list.count()):
            item = self.series_list.item(row)
            if str(item.data(Qt.ItemDataRole.UserRole)) == series_id:
                return True
        return False

    def _on_list_selection(
        self, current: QListWidgetItem | None, _previous
    ) -> None:
        if current is None:
            return
        series_id = str(current.data(Qt.ItemDataRole.UserRole) or "")
        if series_id:
            self._select_series(series_id)

    def _select_series(self, series_id: str, force: bool = False) -> None:
        if not force and self.current is not None and self.current.id == series_id:
            return
        series = self.ctx.repos.series.get(series_id)
        if series is None:
            self._refresh_series_list()
            return
        self._load_series(series)

    def _load_series(self, series: Series) -> None:
        self.current = series
        self.ctx.active_series_id = series.id
        self.title_label.setText(series.name)
        stats = self.ctx.repos.series.stats(series.id)
        self.episodes_badge.set_state(
            count_label(stats["episodes"], "επεισόδιο", "επεισόδια"), "draft"
        )
        self.meta_label.setText(
            f"{short_id('SER', series.id)} · δημιουργήθηκε {format_dt(series.created_at)} "
            f"· ενημερώθηκε {format_dt(series.updated_at)}"
        )
        self.name_edit.setText(series.name)
        self.description_edit.setPlainText(series.description)
        self.style_edit.setPlainText(series.style_prompt)
        self.palette_edit.setText(series.color_palette)
        language_index = self.language_combo.findData(series.language)
        if language_index >= 0:
            self.language_combo.setCurrentIndex(language_index)
        else:
            self.language_combo.setEditText(series.language)
        self.humor_edit.setText(series.humor_type)
        self.duration_spin.setValue(series.target_episode_seconds)
        self.banner.clear()
        self._refresh_stats(stats)
        self._refresh_episodes(series.id)
        self.stack.setCurrentWidget(self.scroll)

    def _refresh_stats(self, stats: dict[str, int]) -> None:
        while self.stats_layout.count():
            item = self.stats_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        self.stats_layout.addWidget(
            stat_card("Χαρακτήρες", str(stats.get("characters", 0)))
        )
        self.stats_layout.addWidget(
            stat_card("Τοποθεσίες", str(stats.get("locations", 0)))
        )
        self.stats_layout.addWidget(
            stat_card("Αντικείμενα", str(stats.get("props", 0)))
        )
        self.stats_layout.addWidget(
            stat_card("Επεισόδια", str(stats.get("episodes", 0)))
        )
        self.stats_layout.addStretch(1)

    def _refresh_episodes(self, series_id: str) -> None:
        episodes = self.ctx.repos.episodes.list_for_series(series_id)
        self.episodes_table.setRowCount(0)
        for row, episode in enumerate(episodes):
            self.episodes_table.insertRow(row)
            self.episodes_table.setItem(
                row, 0, QTableWidgetItem(str(episode.order_index))
            )
            self.episodes_table.setItem(row, 1, QTableWidgetItem(episode.title))
            self.episodes_table.setItem(row, 2, QTableWidgetItem(episode.premise))
            self.episodes_table.setItem(
                row, 3, QTableWidgetItem(status_label(episode.status))
            )
            button = QPushButton("Διαγραφή")
            set_button_variant(button, "ghost")
            button.clicked.connect(
                lambda _checked=False, ep=episode: self._delete_episode(ep)
            )
            self.episodes_table.setCellWidget(row, 4, button)
        self.episodes_hint.setVisible(not episodes)

    def _delete_episode(self, episode) -> None:
        if not confirm(
            self,
            "Διαγραφή επεισοδίου",
            f"Να διαγραφεί το επεισόδιο «{episode.title}»;",
            dangerous=True,
        ):
            return
        self.ctx.repos.episodes.delete(episode.id)
        if self.current is not None:
            self._refresh_episodes(self.current.id)
            self._refresh_stats(self.ctx.repos.series.stats(self.current.id))
            self._refresh_series_list()
            self.banner.show_message("Το επεισόδιο διαγράφηκε.", "warning")

    # ---------------------------------------------------------------- actions
    def _save_series(self) -> None:
        if self.current is None:
            return
        name = self.name_edit.text().strip()
        if not name:
            show_error(self, "Αποθήκευση", "Το όνομα της σειράς είναι υποχρεωτικό.")
            return
        language = str(
            self.language_combo.currentData() or self.language_combo.currentText()
        )
        updated = self.ctx.repos.series.update(
            self.current.id,
            name=name,
            description=self.description_edit.toPlainText().strip(),
            style_prompt=self.style_edit.toPlainText().strip(),
            color_palette=self.palette_edit.text().strip(),
            language=language,
            humor_type=self.humor_edit.text().strip(),
            target_episode_seconds=self.duration_spin.value(),
        )
        if updated is None:
            show_error(self, "Αποθήκευση", "Η σειρά δεν βρέθηκε.")
            return
        self._load_series(updated)
        self._refresh_series_list()
        self.banner.show_message("Η σειρά αποθηκεύτηκε.", "success")
        self.ctx.events.notify_entity("series")

    def _new_series(self) -> None:
        dialog = NewSeriesDialog(self)
        if dialog.exec() != dialog.DialogCode.Accepted:
            return
        name, description = dialog.values()
        if not name:
            show_error(self, "Νέα σειρά", "Το όνομα είναι υποχρεωτικό.")
            return
        series = self.ctx.repos.series.create(name=name, description=description)
        self.ctx.events.notify_entity("series")
        self._refresh_series_list(select_id=series.id)
        self.banner.show_message(
            "Η σειρά δημιουργήθηκε. Πρόσθεσε χαρακτήρες και τοποθεσίες.",
            "success",
        )

    def _delete_series(self) -> None:
        if self.current is None:
            return
        if not confirm(
            self,
            "Διαγραφή σειράς",
            f"Να διαγραφεί η σειρά «{self.current.name}»; Θα διαγραφούν τα επεισόδιά "
            "της. Χαρακτήρες και assets παραμένουν στη βιβλιοθήκη, χωρίς σειρά.",
            dangerous=True,
        ):
            return
        self.ctx.repos.series.delete(self.current.id)
        self.current = None
        if self.ctx.active_series_id:
            self.ctx.active_series_id = None
        self.ctx.events.notify_entity("series")
        self._refresh_series_list()
        if not self.series_list.count():
            self.stack.setCurrentWidget(self.empty_state)

    def _new_episode(self) -> None:
        if self.current is None:
            return
        dialog = NewEpisodeDialog(self)
        if dialog.exec() != dialog.DialogCode.Accepted:
            return
        title, premise = dialog.values()
        if not title:
            show_error(self, "Νέο επεισόδιο", "Ο τίτλος είναι υποχρεωτικός.")
            return
        self.ctx.repos.episodes.create(
            self.current.id, title, premise, language=self.current.language
        )
        self._refresh_episodes(self.current.id)
        self._refresh_stats(self.ctx.repos.series.stats(self.current.id))
        self._refresh_series_list()
        self.banner.show_message(
            "Το επεισόδιο αποθηκεύτηκε. Το σενάριο και το storyboard θα "
            "δημιουργηθούν στο AI Director.",
            "success",
        )

    def _navigate_children(self, page_key: str) -> None:
        if self.current is None:
            return
        self.ctx.active_series_id = self.current.id
        self.ctx.events.navigate_requested.emit(page_key)

    def _on_external_series_change(self) -> None:
        self._refresh_series_list()

    # ---------------------------------------------------------------- lifecycle
    def on_show(self) -> None:
        active = self.ctx.active_series_id
        if active:
            if not self._list_contains(active) and self.search_edit.text():
                self.search_edit.blockSignals(True)
                self.search_edit.clear()
                self.search_edit.blockSignals(False)
            self._refresh_series_list(select_id=active)
            if self._list_contains(active):
                for row in range(self.series_list.count()):
                    item = self.series_list.item(row)
                    if str(item.data(Qt.ItemDataRole.UserRole)) == active:
                        self.series_list.blockSignals(True)
                        self.series_list.setCurrentItem(item)
                        self.series_list.blockSignals(False)
                        break
                return
        self._refresh_series_list()
        if self.current is not None:
            fresh = self.ctx.repos.series.get(self.current.id)
            if fresh is not None:
                self._load_series(fresh)
