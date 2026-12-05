"""Show a copyable startup failure even when application dependencies cannot load."""

from __future__ import annotations

import sys

from app.core.redaction import redact


def show_startup_error(report, saved_path=None):
    try:
        from PySide6.QtWidgets import QApplication
        from app.ui.error_dialog import ErrorDialog
        from app.ui.theme import apply_theme

        application = QApplication.instance() or QApplication(sys.argv[:1])
        apply_theme(application)
        ErrorDialog(report).exec()
        return
    except Exception:
        # A missing Qt wheel/DLL must still leave a visible, copyable report.
        pass
    text = report.as_text()
    if saved_path is not None:
        text += f"\nΑποθηκευμένη αναφορά: {saved_path}\n"
    try:
        _tk_error(report.message, redact(text))
    except Exception:
        _last_resort(redact(text))


def _tk_error(message, report_text):
    import tkinter as tk
    from tkinter import scrolledtext, ttk

    window = tk.Tk()
    window.title("AI Comedy Studio — Σφάλμα εκκίνησης")
    window.geometry("850x560")
    window.minsize(580, 360)
    frame = ttk.Frame(window, padding=18)
    frame.pack(fill="both", expand=True)
    ttk.Label(frame, text=message, wraplength=780, justify="left").pack(fill="x", pady=(0, 12))
    details = scrolledtext.ScrolledText(frame, wrap="word", font=("Consolas", 10))
    details.insert("1.0", report_text)
    details.configure(state="disabled")
    details.pack(fill="both", expand=True)
    buttons = ttk.Frame(frame)
    buttons.pack(fill="x", pady=(12, 0))
    copied = ttk.Label(buttons, text="")

    def copy_error():
        window.clipboard_clear()
        window.clipboard_append(redact(report_text))
        window.update()
        copied.configure(text="Η αναφορά αντιγράφηκε.")

    ttk.Button(buttons, text="Αντιγραφή σφάλματος", command=copy_error).pack(side="left")
    copied.pack(side="left", padx=12)
    ttk.Button(buttons, text="Κλείσιμο", command=window.destroy).pack(side="right")
    window.mainloop()


def _last_resort(report_text):
    if sys.stderr is not None:
        sys.stderr.write(report_text + "\n")
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.user32.MessageBoxW(
            None, report_text + "\nCtrl+C: αντιγραφή αυτής της αναφοράς.",
            "AI Comedy Studio — Σφάλμα εκκίνησης", 0x10,
        )
