"""Database snapshot tools; file copying/integrity checks run outside the UI thread."""

from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from app.core.job_queue import JobCallbacks
from app.ui.helpers import open_path, show_error
from app.ui.widgets import Card, InfoBanner, SectionHeader


class BackupPanel(Card):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.addWidget(SectionHeader("Backups βάσης", "Αυτόματο καθημερινό backup και πριν από κάθε migration."))
        note = QLabel(
            "Τα snapshots περιέχουν τη SQLite βάση. Οι εικόνες/ήχοι παραμένουν στη library. "
            "Η επαναφορά εδώ δημιουργεί νέο αρχείο, χωρίς αντικατάσταση της ανοιχτής βάσης."
        )
        note.setWordWrap(True)
        note.setObjectName("muted")
        layout.addWidget(note)
        row = QHBoxLayout()
        self.create_button = QPushButton("Δημιουργία backup")
        self.create_button.clicked.connect(self._create)
        row.addWidget(self.create_button)
        self.verify_button = QPushButton("Έλεγχος τελευταίου")
        self.verify_button.clicked.connect(self._verify)
        row.addWidget(self.verify_button)
        self.restore_button = QPushButton("Επαναφορά σε νέο αρχείο…")
        self.restore_button.clicked.connect(self._restore)
        row.addWidget(self.restore_button)
        folder = QPushButton("Φάκελος backups")
        folder.clicked.connect(lambda: open_path(self.ctx.db.backups.directory))
        row.addWidget(folder)
        row.addStretch(1)
        layout.addLayout(row)
        self.banner = InfoBanner()
        layout.addWidget(self.banner)

    def _set_busy(self, busy):
        for button in (self.create_button, self.verify_button, self.restore_button):
            button.setEnabled(not busy)

    def _submit(self, operation, task):
        self._set_busy(True)
        self.banner.show_message("Η εργασία backup εκτελείται…")
        try:
            self.ctx.job_queue.submit(
                "database.backup", operation, task,
                callbacks=JobCallbacks(on_finished=self._done, on_failed=self._failed,
                                       on_cancelled=lambda: self._failed("Η εργασία ακυρώθηκε.")),
            )
        except Exception as exc:
            self._set_busy(False)
            show_error(self, operation, str(exc), exception=exc)

    def _create(self):
        manager = self.ctx.db.backups

        def create(_context):
            info = manager.create()
            return {"message": f"Το backup δημιουργήθηκε και επαληθεύτηκε:\n{info.path}\nSHA-256: {info.sha256}"}

        self._submit("Δημιουργία backup", create)

    def _verify(self):
        manager = self.ctx.db.backups
        latest = manager.latest()
        if latest is None:
            show_error(self, "Έλεγχος backup", "Δεν υπάρχει διαθέσιμο backup.")
            return

        def verify(_context):
            version = manager.verify(latest)
            return {"message": f"Το backup είναι έγκυρο (schema v{version}):\n{latest}"}

        self._submit("Έλεγχος backup", verify)

    def _restore(self):
        from pathlib import Path

        manager = self.ctx.db.backups
        source, _ = QFileDialog.getOpenFileName(self, "Backup προς επαναφορά", str(manager.directory), "SQLite (*.sqlite3 *.db)")
        if not source:
            return
        destination, _ = QFileDialog.getSaveFileName(self, "Νέο αρχείο βάσης", "studio-restored.db", "SQLite (*.db)")
        if not destination:
            return

        def restore(_context):
            result = manager.restore_to_new_file(Path(source), Path(destination))
            return {"message": f"Η βάση επαναφέρθηκε και ελέγχθηκε στο νέο αρχείο:\n{result}"}

        self._submit("Επαναφορά backup", restore)

    def _done(self, result):
        self._set_busy(False)
        self.banner.show_message(result["message"], "success")

    def _failed(self, message):
        self._set_busy(False)
        self.banner.show_message(message, "error")
