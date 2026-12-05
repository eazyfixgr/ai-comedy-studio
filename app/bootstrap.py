"""Dependency-light entry point for double-clicking run.py with any Python."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from app.config import default_config_dir
from app.core.diagnostics import ErrorReport

BOOTSTRAP_ENV = "AI_COMEDY_STUDIO_BOOTSTRAP"


def preferred_python(root: Path, *, prefix=None, executable=None, platform_name=None) -> Path | None:
    environment = (root / ".venv").resolve()
    if Path(prefix or sys.prefix).resolve() == environment:
        return None
    name = Path(executable or sys.executable).stem.lower()
    if (platform_name or sys.platform) == "win32":
        names = ["pythonw.exe", "python.exe"] if name.startswith("pythonw") else ["python.exe"]
        candidates = [environment / "Scripts" / candidate for candidate in names]
    else:
        candidates = [environment / "bin" / "python"]
    return next((candidate for candidate in candidates if candidate.is_file()), None)


def application_main(argv) -> int:
    # Keep application imports behind the environment handoff and exception guard.
    from app.main import main

    return main(argv)


def save_startup_report(report: ErrorReport) -> Path:
    path = default_config_dir() / "logs" / "launcher-error.txt"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(report.as_text(), encoding="utf-8")
    return path


def launch(argv: list[str] | None = None) -> int:
    root = Path(__file__).resolve().parents[1]
    arguments = list(sys.argv[1:] if argv is None else argv)
    try:
        interpreter = preferred_python(root)
        if interpreter is not None:
            marker = str((root / ".venv").resolve())
            if os.environ.get(BOOTSTRAP_ENV) == marker:
                raise RuntimeError("Το .venv δεν αναγνωρίζεται σωστά από την Python του. Χρειάζεται έλεγχος του περιβάλλοντος.")
            environment = dict(os.environ)
            environment[BOOTSTRAP_ENV] = marker
            # Absolute script path works from Explorer and from any shell directory.
            # Preserve cwd so relative --workspace/--config-dir arguments keep their meaning.
            return subprocess.run(
                [str(interpreter), str(root / "run.py"), *arguments], env=environment,
                check=False,
            ).returncode
        return application_main(arguments)
    except Exception as exc:
        message = "Η εφαρμογή δεν μπόρεσε να ξεκινήσει."
        if isinstance(exc, ModuleNotFoundError):
            message += f" Λείπει το πακέτο «{exc.name}» από την Python που εκτελεί το πρόγραμμα."
        report = ErrorReport.capture(
            "Εκκίνηση AI Comedy Studio", message, exception=exc,
            context={"python_executable": sys.executable, "python_prefix": sys.prefix,
                     "application_directory": str(root), "working_directory": str(Path.cwd())},
        )
        try:
            path = save_startup_report(report)
        except OSError:
            path = None
        from app.startup_dialog import show_startup_error

        show_startup_error(report, path)
        return 1


if __name__ == "__main__":
    raise SystemExit(launch())
