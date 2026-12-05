"""Application entry point."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication

from app import APP_NAME, __version__
from app.config import AppPaths, default_config_dir, default_workspace_dir
from app.context import AppContext
from app.core.secrets import SecretStore
from app.core.diagnostics import ErrorReport
from app.core.settings_store import SettingsStore
from app.logging_setup import get_logger, setup_logging
from app.ui.main_window import MainWindow
from app.ui.error_dialog import ErrorDialog
from app.ui.error_handler import error_handler
from app.ui.theme import apply_theme, make_app_icon

log = get_logger("main")


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=APP_NAME)
    parser.add_argument("--workspace", type=Path, help="Override workspace directory")
    parser.add_argument(
        "--config-dir", type=Path, help="Override the settings/logs directory"
    )
    parser.add_argument("--version", action="version", version=__version__)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    app = QApplication.instance() or QApplication(sys.argv[:1])
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(__version__)
    app.setOrganizationName("AIComedyStudio")
    app.setWindowIcon(make_app_icon())
    apply_theme(app)
    handler = error_handler()
    handler.install_hooks()
    context = None
    try:
        config_dir = args.config_dir or default_config_dir()
        settings = SettingsStore(config_dir / "settings.json")
        setup_logging(config_dir / "logs")
        workspace = Path(
            args.workspace or settings.workspace_dir() or default_workspace_dir()
        ).expanduser().resolve()
        settings.set("workspace_dir", str(workspace))
        if settings.load_error is not None:
            report = ErrorReport.capture(
                "Ανάκτηση ρυθμίσεων",
                "Οι παλιές ρυθμίσεις δεν διαβάστηκαν. Διατηρήθηκε αντίγραφό τους και φορτώθηκαν οι προεπιλογές.",
                exception=settings.load_error, context={"recovery_copy": str(settings.recovery_copy)},
            )
            log.error("%s", report.as_text())
            ErrorDialog(report).exec()
        paths = AppPaths(config_dir=config_dir, workspace_dir=workspace)
        paths.ensure_dirs()
        log.info("Starting %s %s", APP_NAME, __version__)
        secrets = SecretStore()
        context = AppContext(paths, settings, secrets)
        window = MainWindow(context)
        window.show()
        return app.exec()
    except Exception as exc:
        report = ErrorReport.capture("Εκκίνηση εφαρμογής", exception=exc)
        log.error("%s", report.as_text())
        ErrorDialog(report).exec()
        return 1
    finally:
        try:
            if context is not None:
                context.close()
        except Exception as exc:
            report = ErrorReport.capture("Τερματισμός εφαρμογής", exception=exc)
            log.error("%s", report.as_text())
            ErrorDialog(report).exec()
        finally:
            handler.restore_hooks()
        log.info("Application stopped")


if __name__ == "__main__":
    raise SystemExit(main())
