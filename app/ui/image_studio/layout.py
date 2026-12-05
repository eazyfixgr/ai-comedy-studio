"""Image Studio layout, separate from editing and background orchestration."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox, QHBoxLayout, QLabel, QPushButton, QScrollArea,
    QSplitter, QStackedWidget, QTabWidget, QVBoxLayout, QWidget,
)

from app.ui.image_studio.browser import ImageBrowser
from app.ui.image_studio.compare import ImageComparison
from app.ui.image_studio.controls import ImageControls
from app.ui.image_studio.edit_canvas import EditCanvas
from app.ui.image_studio.reference_board import ReferenceBoard
from app.ui.image_studio.tools import SourceTools
from app.ui.image_studio.history_panel import ImageHistoryPanel
from app.ui.widgets import EmptyState, InfoBanner, JobProgressPanel, PageHeader


def build_image_studio(page):
    root = QVBoxLayout(page)
    root.setContentsMargins(20, 16, 20, 16)
    root.setSpacing(10)
    page.focus_button = QPushButton("Μεγάλο preview")
    page.focus_button.setCheckable(True)
    root.addWidget(PageHeader(
        "Στούντιο εικόνων", "Σύγκριση, στοχευμένες αλλαγές και νέα assets με πλήρες ιστορικό.",
        actions=[page.focus_button],
    ))
    target = QHBoxLayout()
    target.addWidget(QLabel("Σειρά"))
    page.series_combo = QComboBox()
    page.series_combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
    page.series_combo.setMinimumContentsLength(16)
    page.series_combo.setMinimumWidth(150)
    target.addWidget(page.series_combo, 1)
    target.addWidget(QLabel("Οντότητα"))
    page.entity_combo = QComboBox()
    page.entity_combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
    page.entity_combo.setMinimumContentsLength(20)
    page.entity_combo.setMinimumWidth(200)
    target.addWidget(page.entity_combo, 2)
    page.import_button = QPushButton("Εισαγωγή εικόνας…")
    target.addWidget(page.import_button)
    root.addLayout(target)
    page.progress = JobProgressPanel(page.ctx.job_queue)
    root.addWidget(page.progress)
    page.banner = InfoBanner()
    root.addWidget(page.banner)
    page.body = QStackedWidget()
    page.empty = EmptyState("Δεν υπάρχει επιλεγμένη οντότητα", "Δημιούργησε χαρακτήρα, τοποθεσία ή αντικείμενο για να ξεκινήσεις.", "Χαρακτήρες")
    page.empty.action_clicked.connect(lambda: page.ctx.events.navigate_requested.emit("characters"))
    page.body.addWidget(page.empty)
    page.splitter = QSplitter(Qt.Orientation.Horizontal)
    page.splitter.setChildrenCollapsible(False)
    page.browser = ImageBrowser(page.ctx.store)
    page.browser.setMaximumWidth(270)
    page.splitter.addWidget(page.browser)
    center = QWidget()
    center_layout = QVBoxLayout(center)
    center_layout.setContentsMargins(0, 0, 0, 0)
    page.canvas = EditCanvas()
    page.comparison = ImageComparison(source_view=page.canvas)
    center_layout.addWidget(page.comparison, 1)
    page.tools = SourceTools(page.canvas)
    center_layout.addWidget(page.tools)
    source_row = QHBoxLayout()
    page.use_source_button = QPushButton("Αποτέλεσμα → πηγή")
    page.master_source_button = QPushButton("Πηγή από Master")
    page.previous_button = QPushButton("Προηγούμενη εικόνα")
    for button in (page.use_source_button, page.master_source_button, page.previous_button):
        source_row.addWidget(button)
    center_layout.addLayout(source_row)
    approvals = QHBoxLayout()
    page.approve_button = QPushButton("Έγκριση reference")
    page.approve_master_button = QPushButton("Έγκριση ως Master…")
    page.approve_master_button.setProperty("variant", "primary")
    approvals.addWidget(page.approve_button)
    approvals.addWidget(page.approve_master_button)
    approvals.addStretch(1)
    center_layout.addLayout(approvals)
    page.splitter.addWidget(center)
    page.right_tabs = QTabWidget()
    page.right_tabs.setMinimumWidth(280)
    page.right_tabs.setMaximumWidth(420)
    page.controls = ImageControls(page.ctx)
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    scroll.setWidget(page.controls)
    page.right_tabs.addTab(scroll, "Παραγωγή")
    page.board = ReferenceBoard(page.ctx.store, page.ctx.repos.assets)
    page.right_tabs.addTab(page.board, "Refs")
    page.details = ImageHistoryPanel()
    page.right_tabs.addTab(page.details, "Στοιχεία")
    page.splitter.addWidget(page.right_tabs)
    page.splitter.setStretchFactor(1, 1)
    page.splitter.setSizes([200, 700, 320])
    page.body.addWidget(page.splitter)
    root.addWidget(page.body, 1)
