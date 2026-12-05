"""Main application window with sidebar navigation."""

from __future__ import annotations

from PySide6.QtCore import QSettings, QSize, Qt, QTimer, Slot
from PySide6.QtWidgets import (
    QButtonGroup,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app import APP_NAME, __version__
from app.ai.providers.registry import provider_label
from app.context import AppContext
from app.ui.pages.character_studio import CharacterStudioPage
from app.ui.pages.dashboard import DashboardPage
from app.ui.pages.location_studio import LocationStudioPage
from app.ui.pages.placeholder import PlaceholderPage
from app.ui.pages.props_library import PropsLibraryPage
from app.ui.pages.series_page import SeriesPage
from app.ui.pages.settings_page import SettingsPage
from app.ui.image_studio.page import ImageStudioPage
from app.ui.theme import make_app_icon
from app.ui.error_handler import error_handler

NAV_ITEMS = [
    ("dashboard", "Πίνακας ελέγχου"),
    ("series", "Σειρές"),
    ("characters", "Χαρακτήρες"),
    ("locations", "Τοποθεσίες"),
    ("props", "Αντικείμενα"),
    ("__sep_production", "ΠΑΡΑΓΩΓΗ"),
    ("director", "AI Director"),
    ("image", "Στούντιο εικόνων"),
    ("voice", "Στούντιο φωνής"),
    ("editor", "Μοντάζ"),
    ("export", "Εξαγωγή"),
    ("__sep_system", "ΣΥΣΤΗΜΑ"),
    ("settings", "Ρυθμίσεις"),
]


class MainWindow(QMainWindow):
    def __init__(self, ctx: AppContext):
        super().__init__()
        self.ctx = ctx
        self.ctx.job_queue.error_reported.connect(error_handler().report)
        self.setWindowTitle(f"{APP_NAME} {__version__}")
        self.setWindowIcon(make_app_icon())
        self.setMinimumSize(QSize(1180, 760))
        self._qt_settings = QSettings("AIComedyStudio", "AIComedyStudio")
        geometry = self._qt_settings.value("window/geometry")
        if geometry is not None:
            self.restoreGeometry(geometry)
        else:
            self.resize(1440, 900)

        self.pages: dict[str, QWidget] = {}
        self.nav_buttons: dict[str, QPushButton] = {}
        self._build_pages()
        self._build_ui()
        self._build_status_bar()

        self.ctx.events.navigate_requested.connect(self.navigate)
        self.ctx.events.image_requested.connect(self._open_image_studio)
        self.ctx.events.settings_changed.connect(self._update_status)
        self.ctx.job_queue.queue_changed.connect(self._update_status, Qt.ConnectionType.QueuedConnection)

        last_page = str(self.ctx.settings.get("ui.last_page", "dashboard"))
        self.navigate(last_page if last_page in self.pages else "dashboard")
        self._update_status()

    # ---------------------------------------------------------------- build
    def _build_pages(self) -> None:
        self.pages["dashboard"] = DashboardPage(self.ctx)
        self.pages["series"] = SeriesPage(self.ctx)
        self.pages["characters"] = CharacterStudioPage(self.ctx)
        self.pages["locations"] = LocationStudioPage(self.ctx)
        self.pages["props"] = PropsLibraryPage(self.ctx)
        self.pages["director"] = PlaceholderPage(
            "AI Director",
            "Από μια ιδέα σε ολοκληρωμένο επεισόδιο με δομημένο σενάριο και storyboard.",
            "Milestone 3",
            "Ο AI Director θα παίρνει τους εγκεκριμένους χαρακτήρες και χώρους και θα "
            "παράγει δομημένο επεισόδιο: ιδέα, σενάριο, σκηνές, πλάνα και διαλόγους "
            "με validation από Pydantic schemas.",
            [
                "Idea Generator και Script Writer",
                "Scene Planner, Shot Planner και Reference Resolver",
                "Structured storyboard JSON (Episode → Scene → Shot → Dialogue)",
                "Χειροκίνητη επεξεργασία πλάνων και ατακών",
                "New Episode From Template (π.χ. Bob & Anna — Car Conversation)",
                "Production Planner με ξεχωριστές εργασίες για εικόνες, φωνές και υπότιτλους",
            ],
            "Οι χαρακτήρες, οι τοποθεσίες, τα επεισόδια και το ιστορικό εκδόσεων "
            "αποθηκεύονται ήδη, ώστε ο Director να χτίσει πάνω τους χωρίς migration.",
        )
        self.pages["image"] = ImageStudioPage(self.ctx)
        self.pages["voice"] = PlaceholderPage(
            "Στούντιο φωνής",
            "Σταθερή φωνή ανά χαρακτήρα και audio clips με timestamps.",
            "Milestone 5",
            "Το voice profile ανά χαρακτήρα (provider, voice ID, μοντέλο, γλώσσα) "
            "υπάρχει ήδη στην καρτέλα «Φωνή». Το Studio θα παράγει και θα διαχειρίζεται "
            "τα ηχητικά clips.",
            [
                "TTS με ElevenLabs και offline mock providers",
                "Emotion presets και ρυθμίσεις ανά συναίσθημα",
                "Ξεχωριστά clips ανά ατάκα (αλλαγή μιας λέξης χωρίς re-render όλου του διαλόγου)",
                "Timestamps για word-level υπότιτλους",
                "Εισαγωγή δικών σας ηχογραφήσεων",
            ],
            "Τα κλειδιά ElevenLabs αποθηκεύονται από τις Ρυθμίσεις → AI providers.",
        )
        self.pages["editor"] = PlaceholderPage(
            "Μοντάζ",
            "Στατικές εικόνες, κίνηση κάμερας, υπότιτλοι και ήχος σε ένα timeline.",
            "Milestone 5",
            "Ο editor θα διαβάζει το ίδιο timeline model με τον renderer, ώστε το "
            "preview και το export να έχουν ακριβώς τους ίδιους χρόνους και θέσεις.",
            [
                "Tracks V1, V2, T1, A1, A2, A3",
                "Zoom in/out, pan, cuts, fades",
                "Υπότιτλοι με highlight ανά λέξη και templates",
                "Αναλογίες 9:16, 4:5, 1:1, 16:9 με safe areas",
                "Preview με Qt Multimedia",
                "Ένα κοινό Timeline Model για preview και export",
            ],
            "Η υποδομή episodes, scenes, shots και timeline_clips υπάρχει ήδη στη βάση.",
        )
        self.pages["export"] = PlaceholderPage(
            "Εξαγωγή",
            "Τελικό MP4 με σωστό συγχρονισμό εικόνων, φωνών και υποτίτλων.",
            "Milestone 5-6",
            "Το export θα παράγεται από το ίδιο timeline model μέσω FFmpeg, με presets "
            "και ελέγχους πριν την τελική κωδικοποίηση.",
            [
                "Presets ανά πλατφόρμα και αναλογία",
                "FFmpeg pipeline με σταθερό timing",
                "Batch export και ουρά εργασιών",
                "Έλεγχος κόστους πριν από μαζική παραγωγή",
                "Backups και recovery από crashes",
            ],
            "Το FFmpeg εντοπίζεται αυτόματα και εμφανίζεται στις Ρυθμίσεις.",
        )
        self.pages["settings"] = SettingsPage(self.ctx)

    def _build_ui(self) -> None:
        central = QWidget()
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        sidebar = QWidget()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(228)
        side_layout = QVBoxLayout(sidebar)
        side_layout.setContentsMargins(12, 18, 12, 14)
        side_layout.setSpacing(2)

        brand_row = QHBoxLayout()
        brand_row.setContentsMargins(8, 0, 8, 8)
        brand_row.setSpacing(9)
        logo = QLabel()
        logo.setPixmap(make_app_icon().pixmap(34, 34))
        brand_row.addWidget(logo)
        brand_text = QVBoxLayout()
        brand_text.setSpacing(0)
        app_name = QLabel("AI Comedy Studio")
        app_name.setObjectName("appName")
        tagline = QLabel("Παραγωγή επεισοδίων")
        tagline.setObjectName("appTagline")
        brand_text.addWidget(app_name)
        brand_text.addWidget(tagline)
        brand_row.addLayout(brand_text, 1)
        side_layout.addLayout(brand_row)
        side_layout.addSpacing(8)

        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        for key, label in NAV_ITEMS:
            if key.startswith("__sep"):
                separator = QLabel(label)
                separator.setObjectName("muted")
                separator.setStyleSheet(
                    "font-size: 10px; font-weight: 600; letter-spacing: 1px; "
                    "padding: 12px 12px 4px 12px;"
                )
                side_layout.addWidget(separator)
                continue
            button = QPushButton(label)
            button.setObjectName("navButton")
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(
                lambda _checked=False, page_key=key: self.navigate(page_key)
            )
            self.nav_group.addButton(button)
            self.nav_buttons[key] = button
            side_layout.addWidget(button)

        side_layout.addStretch(1)
        version_label = QLabel(f"v{__version__} · Image Studio")
        version_label.setObjectName("muted")
        version_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        side_layout.addWidget(version_label)
        root.addWidget(sidebar)

        content_area = QWidget()
        content_area.setObjectName("contentArea")
        content_layout = QVBoxLayout(content_area)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)
        self.stack = QStackedWidget()
        self._page_indices: dict[str, int] = {}
        for key in (
            "dashboard",
            "series",
            "characters",
            "locations",
            "props",
            "director",
            "image",
            "voice",
            "editor",
            "export",
            "settings",
        ):
            page = self.pages[key]
            index = self.stack.addWidget(page)
            self._page_indices[key] = index
        content_layout.addWidget(self.stack)
        root.addWidget(content_area, 1)
        self.setCentralWidget(central)

    def _build_status_bar(self) -> None:
        self.keys_label = QLabel("")
        self.jobs_label = QLabel("")
        self.statusBar().addPermanentWidget(self.keys_label)
        self.statusBar().addPermanentWidget(self.jobs_label)
        self.statusBar().addPermanentWidget(self._separator_label())
        hint = QLabel(
            "Τα API keys μένουν στο Windows Credential Manager"
        )
        hint.setObjectName("muted")
        self.statusBar().addPermanentWidget(hint)

    @staticmethod
    def _separator_label() -> QLabel:
        label = QLabel("·")
        label.setObjectName("muted")
        return label

    # ---------------------------------------------------------------- navigation
    @Slot(str, str, str)
    def _open_image_studio(self, entity_type, entity_id, asset_id):
        self.navigate("image")
        self.pages["image"].open_entity_asset(entity_type, entity_id, asset_id)

    def navigate(self, key: str) -> None:
        if key not in self.pages:
            key = "dashboard"
        button = self.nav_buttons.get(key)
        if button is not None and not button.isChecked():
            button.setChecked(True)
        self.stack.setCurrentIndex(self._page_indices[key])
        page = self.pages[key]
        on_show = getattr(page, "on_show", None)
        if callable(on_show):
            on_show()
        self.ctx.settings.set("ui.last_page", key)
        self._update_status()

    @Slot()
    def _update_status(self) -> None:
        if not hasattr(self, "keys_label"):
            return
        key_parts = []
        for provider in ("openai", "gemini", "elevenlabs"):
            has_key = self.ctx.secrets.has_api_key(provider)
            key_parts.append(
                f"{provider_label(provider)}: {'key' if has_key else '—'}"
            )
        self.keys_label.setText("  ·  ".join(key_parts))
        active = len(self.ctx.job_queue.active_job_ids())
        if self.ctx.job_queue.is_paused():
            self.jobs_label.setText("Ουρά σε παύση")
        elif active:
            self.jobs_label.setText(f"Ενεργές εργασίες: {active}")
        else:
            self.jobs_label.setText("Ουρά ελεύθερη")

    # ---------------------------------------------------------------- close
    def closeEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        active = self.ctx.job_queue.active_job_ids()
        if active and not getattr(self, "_shutdown_pending", False):
            from app.ui.helpers import confirm

            if not confirm(
                self,
                "Ενεργές εργασίες",
                f"Υπάρχουν {len(active)} εργασίες σε εξέλιξη. Αν τερματίσεις, θα "
                "ακυρωθούν. Να κλείσει η εφαρμογή;",
                dangerous=True,
            ):
                event.ignore()
                return
        self._qt_settings.setValue("window/geometry", self.saveGeometry())
        if not self.ctx.close(timeout=0):
            self._shutdown_pending = True
            self.statusBar().showMessage("Αναμονή ολοκλήρωσης της τρέχουσας κλήσης και ασφαλούς αποθήκευσης…")
            event.ignore()
            QTimer.singleShot(250, self.close)
            return
        event.accept()
