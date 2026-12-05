"""Studio page composition; each responsibility lives in a small module."""

from typing import ClassVar

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QScrollArea, QSplitter, QStackedWidget, QVBoxLayout, QWidget

from app.context import AppContext
from app.ui.entity_list import EntityListPane
from app.ui.studio.entities import StudioEntityMixin
from app.ui.studio.generation import StudioGenerationMixin
from app.ui.studio.layout import StudioLayoutMixin
from app.ui.studio.references import StudioReferenceMixin
from app.ui.widgets import EmptyState, PageHeader


class BaseStudioPage(
    StudioLayoutMixin, StudioEntityMixin, StudioReferenceMixin,
    StudioGenerationMixin, QWidget,
):
    entity_type = ""
    page_title = ""
    page_subtitle = ""
    create_text = "Νέο"
    prefix = "ENT"
    roles: ClassVar[dict[str, str]] = {}
    empty_title = ""
    empty_body = ""

    def __init__(self, ctx: AppContext, parent: QWidget | None = None):
        super().__init__(parent)
        self.ctx = ctx
        self.entity = None
        self.candidates = {}
        self.selected_asset_id = None
        self._busy = False
        self._busy_kind = ""
        self._last_active_series = None
        root = QVBoxLayout(self)
        root.setContentsMargins(22, 18, 22, 18)
        root.setSpacing(14)
        root.addWidget(PageHeader(self.page_title, self.page_subtitle))
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setChildrenCollapsible(False)
        self.list_pane = EntityListPane(self.create_text)
        splitter.addWidget(self.list_pane)
        self.stack = QStackedWidget()
        self.empty_state = EmptyState(self.empty_title, self.empty_body, self.create_text)
        self.empty_state.action_clicked.connect(self._new_entity)
        self.stack.addWidget(self.empty_state)
        self.editor_scroll = QScrollArea()
        self.editor_scroll.setWidgetResizable(True)
        self.editor_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.editor_scroll.setWidget(self._build_editor())
        self.stack.addWidget(self.editor_scroll)
        splitter.addWidget(self.stack)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([300, 1000])
        root.addWidget(splitter, 1)
        self.list_pane.selection_changed.connect(self._select_entity)
        self.list_pane.create_requested.connect(self._new_entity)
        self.list_pane.filter_changed.connect(self._refresh_list)
        ctx.events.series_changed.connect(self._refresh_series)
        ctx.events.settings_changed.connect(self._on_settings_changed)
        self._refresh_series()
        self._refresh_list()

    def build_identity_form(self) -> QWidget:
        raise NotImplementedError

    def load_identity_form(self, entity) -> None:
        raise NotImplementedError

    def collect_identity(self) -> dict:
        raise NotImplementedError

    def build_extra_tabs(self) -> list[tuple[str, QWidget]]:
        return []

    def on_entity_loaded(self, entity) -> None:
        pass
