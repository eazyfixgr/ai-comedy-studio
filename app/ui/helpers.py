"""Small UI helpers shared by pages."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QMessageBox, QWidget

from app.context import AppContext
from app.core.diagnostics import ErrorReport, current_report
from app.ui.error_dialog import ErrorDialog
from app.logging_setup import get_logger

log = get_logger("ui")

STATUS_LABELS = {
    "draft": "Πρόχειρο",
    "needs_review": "Προς έλεγχο",
    "approved": "Εγκεκριμένο",
    "rejected": "Απορρίφθηκε",
    "queued": "Σε αναμονή",
    "running": "Σε εξέλιξη",
    "succeeded": "Ολοκληρώθηκε",
    "failed": "Απέτυχε",
    "cancelled": "Ακυρώθηκε",
    "interrupted": "Διακόπηκε",
}

JOB_STATUSES = ("queued", "running", "succeeded", "failed", "cancelled", "interrupted")


def status_label(status: str) -> str:
    return STATUS_LABELS.get(status, status)


def format_dt(value: datetime | None) -> str:
    if value is None:
        return "—"
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone().strftime("%d/%m/%Y %H:%M")


def short_id(prefix: str, identifier: str) -> str:
    return f"{prefix}-{(identifier or '')[:6].upper()}"


def count_label(count: int, singular: str, plural: str) -> str:
    return f"{count} {singular if count == 1 else plural}"


def series_name(ctx: AppContext, series_id: str | None) -> str:
    if not series_id:
        return "Χωρίς σειρά"
    series = ctx.repos.series.get(series_id)
    return series.name if series else "Άγνωστη σειρά"


def format_money(amount: float | None) -> str:
    if amount is None:
        return "—"
    return f"${amount:,.3f}"


def humanize_seconds(seconds: int) -> str:
    if seconds < 60:
        return f"{seconds} δευτ."
    minutes, rest = divmod(seconds, 60)
    return f"{minutes}′ {rest}″"


def show_error(
    parent: QWidget | None, title: str, message: str | ErrorReport, *,
    exception: BaseException | None = None, details: str = "", context: dict | None = None,
) -> None:
    report = message if isinstance(message, ErrorReport) else current_report(
        title, message, exception=exception, details=details, context=context,
    )
    log.error("%s", report.as_text())
    ErrorDialog(report, parent).exec()


def show_info(parent: QWidget, title: str, message: str) -> None:
    box = QMessageBox(parent)
    box.setIcon(QMessageBox.Icon.Information)
    box.setWindowTitle(title)
    box.setText(message)
    box.setStandardButtons(QMessageBox.StandardButton.Ok)
    box.exec()


def confirm(parent: QWidget, title: str, message: str, dangerous: bool = False) -> bool:
    box = QMessageBox(parent)
    box.setIcon(
        QMessageBox.Icon.Warning if dangerous else QMessageBox.Icon.Question
    )
    box.setWindowTitle(title)
    box.setText(message)
    box.setStandardButtons(
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
    )
    box.button(QMessageBox.StandardButton.Yes).setText("Ναι")
    box.button(QMessageBox.StandardButton.No).setText("Όχι")
    return box.exec() == QMessageBox.StandardButton.Yes


def check_budget_and_confirm(
    parent: QWidget,
    ctx: AppContext,
    estimated_cost: float | None,
    action_label: str,
) -> bool:
    estimated = float(estimated_cost or 0.0)
    try:
        spent_today = ctx.repos.usage.spent_today()
        spent_month = ctx.repos.usage.spent_this_month()
    except Exception as exc:
        show_error(parent, "Έλεγχος κόστους", "Δεν ήταν δυνατός ο έλεγχος budget.", exception=exc)
        return False
    daily = float(ctx.settings.get("budget.daily_usd", 5.0) or 0.0)
    monthly = float(ctx.settings.get("budget.monthly_usd", 50.0) or 0.0)
    threshold = float(ctx.settings.get("budget.confirm_batch_over_usd", 1.0) or 0.0)

    if estimated > 0 and daily > 0 and spent_today + estimated > daily:
        show_error(
            parent,
            "Ημερήσιο όριο κόστους",
            f"Η εκτίμηση (${estimated:.3f}) ξεπερνά το ημερήσιο budget. "
            f"Έχουν ήδη καταγραφεί ${spent_today:.3f} από ${daily:.2f}. "
            "Άλλαξε το όριο στις Ρυθμίσεις ή δοκίμασε αύριο.",
        )
        return False
    if estimated > 0 and monthly > 0 and spent_month + estimated > monthly:
        show_error(
            parent,
            "Μηνιαίο όριο κόστους",
            f"Η εκτίμηση (${estimated:.3f}) ξεπερνά το μηνιαίο budget. "
            f"Έχουν ήδη καταγραφεί ${spent_month:.3f} από ${monthly:.2f}.",
        )
        return False
    if estimated > 0 and threshold > 0 and estimated >= threshold:
        return confirm(
            parent,
            "Επιβεβαίωση κόστους",
            f"{action_label}\n\nΕκτιμώμενο κόστος: ${estimated:.3f}.\n"
            "Θέλεις να συνεχίσεις;",
        )
    return True


def open_path(path: Path | str) -> None:
    if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
        show_error(None, "Άνοιγμα αρχείου", f"Δεν ήταν δυνατό το άνοιγμα:\n{path}")
