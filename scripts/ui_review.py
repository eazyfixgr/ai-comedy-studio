"""Offline reliability/UI smoke with screenshots in an explicitly chosen directory."""

from __future__ import annotations

import argparse
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
if "--native" not in sys.argv:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QFontDatabase  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QScrollArea  # noqa: E402

from app.ai.providers.base import ProviderError  # noqa: E402
from app.ai.providers.mock import MockImageProvider  # noqa: E402
from app.config import AppPaths  # noqa: E402
from app.context import AppContext  # noqa: E402
from app.core.diagnostics import ErrorReport  # noqa: E402
from app.core.secrets import InMemoryBackend, SecretStore  # noqa: E402
from app.core.settings_store import SettingsStore  # noqa: E402
from app.ui.backup_panel import BackupPanel  # noqa: E402
from app.ui.error_dialog import ErrorDialog  # noqa: E402
from app.ui.jobs_dialog import JobsDialog  # noqa: E402
from app.ui.main_window import MainWindow  # noqa: E402
from app.ui.theme import apply_theme  # noqa: E402


class FailSecondImage(MockImageProvider):
    def __init__(self):
        self.calls = 0

    def generate(self, request):
        self.calls += 1
        if self.calls == 2:
            raise ProviderError("Δοκιμαστικό σφάλμα — η πρώτη εικόνα διατηρείται.")
        return super().generate(request)


def wait_for(predicate):
    for _ in range(500):
        QApplication.processEvents()
        if predicate():
            return
        QTest.qWait(10)
    raise TimeoutError("UI review job did not finish")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--native", action="store_true")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    app = QApplication([])
    if not QFontDatabase.families() and sys.platform == "win32":
        for name in ("segoeui.ttf", "segoeuib.ttf"):
            QFontDatabase.addApplicationFont(str(Path(os.environ["WINDIR"]) / "Fonts" / name))
    apply_theme(app)
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        paths = AppPaths(root / "config", root / "workspace")
        ctx = AppContext(paths, SettingsStore(paths.settings_file), SecretStore(InMemoryBackend()))
        series = ctx.repos.series.create("Bob & Anna", description="Offline έλεγχος αξιοπιστίας")
        character = ctx.repos.characters.create("Bob", series.id, description="Cartoon άντρας με πορτοκαλί μπλούζα")
        provider = FailSecondImage()
        ctx.production.resolve_provider = lambda *_args: provider
        job_id = ctx.production.submit_concepts(
            provider_name="mock", entity_type="character", entity_id=character.id,
            idea="Μεγάλο preview", count=2, size="512x512", quality="medium",
        )
        wait_for(lambda: ctx.repos.jobs.get(job_id).status == "failed")
        row = ctx.repos.jobs.get(job_id)
        checkpoint = next(iter(row.result_json["checkpoints"].values()))
        ctx.generation_service().approve_asset_as_master("character", character.id, checkpoint["asset_ids"][0])
        window = MainWindow(ctx)
        window.resize(1440, 900)
        window.show()
        window.navigate("characters")
        page = window.pages["characters"]
        page._refresh_list(select_id=character.id)
        page._on_concept_finished(checkpoint)
        app.processEvents()
        window.grab().save(str(args.output / "studio.png"))

        report = ErrorReport.from_dict(row.result_json["error_report"])
        dialog = ErrorDialog(report, window)
        dialog.toggle_details.setChecked(True)
        dialog.show()
        dialog.copy_report()
        app.processEvents()
        assert "Traceback" in QApplication.clipboard().text()
        dialog.grab().save(str(args.output / "error-details.png"))
        dialog.close()

        jobs = JobsDialog(ctx, window)
        jobs.show()
        jobs.table.setCurrentCell(0, 0)
        app.processEvents()
        jobs.grab().save(str(args.output / "jobs.png"))
        jobs.close()

        window.navigate("settings")
        settings = window.pages["settings"]
        backup = settings.findChild(BackupPanel)
        backup._create()
        wait_for(lambda: backup.create_button.isEnabled())
        settings.findChild(QScrollArea).ensureWidgetVisible(backup)
        app.processEvents()
        window.grab().save(str(args.output / "backups.png"))
        assert ctx.close()
        window.close()
        app.processEvents()
    print(f"UI reliability review OK ({'native' if args.native else 'offscreen'}): {args.output}")


if __name__ == "__main__":
    main()
