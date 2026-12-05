import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

from app import bootstrap
from app import __version__
from app.core.diagnostics import ErrorReport


def test_system_python_hands_off_to_project_environment(tmp_path, monkeypatch):
    interpreter = tmp_path / "project with spaces" / ".venv" / "Scripts" / "python.exe"
    interpreter.parent.mkdir(parents=True)
    interpreter.touch()
    assert bootstrap.preferred_python(
        interpreter.parents[2], prefix=tmp_path / "system", executable="python.exe", platform_name="win32",
    ) == interpreter
    assert bootstrap.preferred_python(
        interpreter.parents[2], prefix=interpreter.parents[1], platform_name="win32",
    ) is None
    calls = []
    monkeypatch.setattr(bootstrap, "preferred_python", lambda _root: interpreter)
    monkeypatch.delenv(bootstrap.BOOTSTRAP_ENV, raising=False)
    monkeypatch.setattr(bootstrap.subprocess, "run", lambda command, **options: (
        calls.append((command, options)) or SimpleNamespace(returncode=0)
    ))
    assert bootstrap.launch(["--workspace", "ελληνικός φάκελος"]) == 0
    command, options = calls[0]
    assert command[0] == str(interpreter)
    assert Path(command[1]).is_absolute() and Path(command[1]).name == "run.py"
    assert command[-1] == "ελληνικός φάκελος" and "cwd" not in options
    assert options["env"][bootstrap.BOOTSTRAP_ENV]


def test_pythonw_is_preserved_and_handoff_does_not_loop(tmp_path, monkeypatch):
    root = tmp_path / "studio"
    scripts = root / ".venv" / "Scripts"
    scripts.mkdir(parents=True)
    (scripts / "python.exe").touch()
    (scripts / "pythonw.exe").touch()
    assert bootstrap.preferred_python(root, prefix=tmp_path, executable="pythonw.exe", platform_name="win32").name == "pythonw.exe"
    reports = []
    monkeypatch.setattr(bootstrap, "preferred_python", lambda _root: scripts / "python.exe")
    actual_root = Path(bootstrap.__file__).resolve().parents[1]
    monkeypatch.setenv(bootstrap.BOOTSTRAP_ENV, str((actual_root / ".venv").resolve()))
    monkeypatch.setattr(bootstrap, "save_startup_report", lambda _report: None)
    from app import startup_dialog
    monkeypatch.setattr(startup_dialog, "show_startup_error", lambda report, _path: reports.append(report))
    assert bootstrap.launch([]) == 1
    assert reports and ".venv" in reports[0].traceback_text


def test_import_failure_is_visible_copyable_and_saved(tmp_path, monkeypatch):
    reports = []
    monkeypatch.setattr(bootstrap, "preferred_python", lambda _root: None)
    monkeypatch.setattr(bootstrap, "default_config_dir", lambda: tmp_path)

    def missing_dependency(_arguments):
        raise ModuleNotFoundError("No module named 'sqlalchemy'", name="sqlalchemy")

    monkeypatch.setattr(bootstrap, "application_main", missing_dependency)
    from app import startup_dialog
    monkeypatch.setattr(startup_dialog, "show_startup_error", lambda report, path: reports.append((report, path)))
    assert bootstrap.launch([]) == 1
    report, path = reports[0]
    assert "sqlalchemy" in report.message and "missing_dependency" in report.traceback_text
    assert sys.executable in report.as_text()
    assert path.read_text(encoding="utf-8") == report.as_text()


def test_startup_error_reuses_shared_copy_dialog(qapp, monkeypatch):
    from app import startup_dialog
    from app.ui.error_dialog import ErrorDialog
    from PySide6.QtWidgets import QApplication

    copied = []

    def show(dialog):
        dialog.copy_report()
        copied.append(QApplication.clipboard().text())

    monkeypatch.setattr(ErrorDialog, "exec", show)
    report = ErrorReport.capture("Εκκίνηση", "Λείπει πακέτο", details="Technical details")
    startup_dialog.show_startup_error(report)
    assert copied == [report.as_text()]


def test_root_launcher_version_works_from_a_different_directory(tmp_path):
    root = Path(__file__).resolve().parents[1]
    environment = {key: value for key, value in os.environ.items() if key != bootstrap.BOOTSTRAP_ENV}
    result = subprocess.run(
        [sys.executable, str(root / "run.py"), "--version"], cwd=tmp_path,
        env=environment, capture_output=True, text=True, timeout=30,
    )
    assert result.returncode == 0, result.stderr
    assert __version__ in result.stdout


def test_missing_qt_still_delivers_full_report_to_fallback(monkeypatch):
    import builtins
    from app import startup_dialog

    original_import = builtins.__import__
    calls = []

    def missing_qt(name, *args, **kwargs):
        if name.startswith("PySide6"):
            raise ModuleNotFoundError("No module named PySide6", name="PySide6")
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", missing_qt)
    monkeypatch.setattr(startup_dialog, "_tk_error", lambda message, text: calls.append((message, text)))
    report = ErrorReport.capture("Εκκίνηση", "Λείπει PySide6", details="Complete startup details")
    startup_dialog.show_startup_error(report)
    assert calls == [(report.message, report.as_text())]
