from __future__ import annotations

import logging
import threading

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPushButton

from app.core.diagnostics import ErrorReport
from app.core.job_queue import JobCallbacks
from app.core.redaction import register_secret
from app.logging_setup import RedactingFormatter
from app.ui.error_dialog import ErrorDialog
from app.ui.error_handler import ErrorHandler


def wait_for(predicate, timeout=3000):
    for _ in range(timeout // 10):
        QApplication.processEvents()
        if predicate():
            return True
        QTest.qWait(10)
    return predicate()


def captured_error():
    try:
        raise OSError("Ελληνικό μήνυμα: Authorization=Bearer secret-token-555")
    except OSError as exc:
        return ErrorReport.capture("Αποθήκευση εικόνας", exception=exc, context={"job_id": "JOB-7"})


def test_error_dialog_copies_full_greek_traceback_without_secrets(qapp):
    register_secret("secret-token-555")
    report = captured_error()
    dialog = ErrorDialog(report)
    dialog.toggle_details.setChecked(True)
    dialog.copy_button.click()
    copied = QApplication.clipboard().text()
    assert "Traceback" in copied
    assert "test_error_reports.py" in copied
    assert "OSError" in copied and "Ελληνικό μήνυμα" in copied
    assert "JOB-7" in copied and report.report_id in copied
    assert "secret-token-555" not in copied
    assert dialog.details.toPlainText() == copied
    dialog.close()


def test_report_and_log_redact_unknown_key_formats_and_registered_values():
    register_secret("unusual-credential-123456")
    text = "api_key=unusual-credential-123456 ?key=AIzaSomeLongSecretValue12345"
    report = ErrorReport.capture("Test", text, details="xi-api-key: eleven-secret-value")
    restored = ErrorReport.from_dict(report.to_dict())
    assert "unusual-credential-123456" not in restored.as_text()
    assert "eleven-secret-value" not in restored.as_text()
    assert "AIzaSomeLongSecretValue12345" not in restored.as_text()
    record = logging.LogRecord("test", logging.ERROR, __file__, 1, "%s", (text,), None)
    formatted = RedactingFormatter("%(message)s").format(record)
    assert "unusual-credential-123456" not in formatted


def test_provider_failure_includes_full_response_and_request_id():
    import httpx
    from app.ai.providers.http_util import raise_for_provider

    register_secret("fake-provider-secret-123456")
    response = httpx.Response(
        400, headers={"x-request-id": "req-debug-42"},
        json={"error": {"message": "Μη έγκυρο αίτημα"},
              "debug": "x" * 800 + "fake-provider-secret-123456" + "END-OF-RESPONSE"},
    )
    try:
        raise_for_provider(response, "OpenAI", "openai")
    except Exception as exc:
        report = ErrorReport.capture("Παραγωγή", exception=exc)
    assert "END-OF-RESPONSE" in report.as_text()
    assert "req-debug-42" in report.as_text() and "HTTP 400" in report.as_text()
    assert "fake-provider-secret-123456" not in report.as_text()


def test_background_errors_are_delivered_on_ui_thread_once(qapp):
    handler = ErrorHandler()
    report = captured_error()
    thread = threading.Thread(target=lambda: (handler.report(report), handler.report(report)))
    thread.start()
    thread.join()
    assert wait_for(lambda: handler.dialog is not None)
    assert handler.dialog.thread() == qapp.thread()
    assert len(handler._pending) == 0
    handler.dialog.accept()
    assert handler.dialog is None


def test_worker_and_callback_errors_preserve_traceback_and_queue_survives(studio):
    reports = []
    studio.job_queue.error_reported.connect(reports.append)

    def fail(_context):
        raise ValueError("Αποτυχία παραγωγής")

    job_id = studio.job_queue.submit("test.failure", "Παραγωγή", fail)
    assert wait_for(lambda: len(reports) == 1)
    record = studio.repos.jobs.get(job_id)
    report = ErrorReport.from_dict(record.result_json["error_report"])
    assert "ValueError" in report.traceback_text and job_id in report.as_text()

    def bad_callback(_result):
        raise RuntimeError("Αποτυχία ενημέρωσης οθόνης")

    studio.job_queue.submit("test.callback", "Callback", lambda _ctx: {}, callbacks=JobCallbacks(
        on_finished=bad_callback,
    ))
    assert wait_for(lambda: len(reports) == 2)
    assert "bad_callback" in reports[1].traceback_text
    completed = []
    studio.job_queue.submit("test.after", "After", lambda _ctx: {}, callbacks=JobCallbacks(
        on_finished=completed.append,
    ))
    assert wait_for(lambda: len(completed) == 1)


def test_main_window_displays_one_background_error_dialog(studio):
    from app.ui.error_handler import error_handler
    from app.ui.main_window import MainWindow

    window = MainWindow(studio)
    handler = error_handler()
    window.show()
    try:
        def fail(_context):
            raise RuntimeError("Αποτυχία με πλήρη τεχνική αναφορά")

        job_id = studio.job_queue.submit("test.ui", "Έλεγχος παραθύρου", fail)
        assert wait_for(lambda: handler.dialog is not None)
        assert job_id in handler.dialog.report.as_text()
        assert "RuntimeError" in handler.dialog.report.traceback_text
        assert not handler._pending
        handler.dialog.copy_report()
        assert "Αποτυχία με πλήρη τεχνική αναφορά" in QApplication.clipboard().text()
        handler.dialog.accept()
    finally:
        window.hide()
        window.deleteLater()


def test_startup_failure_uses_copyable_error_dialog(qapp, tmp_path, monkeypatch):
    from app import main as entry

    reports = []
    monkeypatch.setattr(entry.ErrorDialog, "exec", lambda dialog: reports.append(dialog.report))

    def broken_context(*_args, **_kwargs):
        raise OSError("Η βάση δεν είναι προσβάσιμη")

    monkeypatch.setattr(entry, "AppContext", broken_context)
    code = entry.main(["--workspace", str(tmp_path / "workspace"), "--config-dir", str(tmp_path / "config")])
    assert code == 1 and len(reports) == 1
    assert "broken_context" in reports[0].traceback_text


def test_unhandled_qt_slot_and_python_thread_use_shared_handler(qapp):
    handler = ErrorHandler()
    handler.install_hooks()
    button = QPushButton("Test")
    try:
        def broken_slot():
            raise ValueError("Σφάλμα Qt slot")

        button.clicked.connect(broken_slot)
        button.click()
        assert wait_for(lambda: handler.dialog is not None)
        assert "broken_slot" in handler.dialog.report.traceback_text
        handler.dialog.accept()

        def broken_thread():
            raise RuntimeError("Σφάλμα thread")

        thread = threading.Thread(target=broken_thread, name="unhandled-test-thread")
        thread.start()
        thread.join()
        assert wait_for(lambda: handler.dialog is not None)
        assert "unhandled-test-thread" in handler.dialog.report.as_text()
        handler.dialog.accept()
    finally:
        handler.restore_hooks()
        button.deleteLater()
