"""Readable prompt/provenance history with complete technical data on demand."""

import json
from datetime import datetime

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QPlainTextEdit, QToolButton, QVBoxLayout, QWidget
from app.ui.helpers import format_dt
from app.schemas.constants import role_label


class ImageHistoryPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.data = {}
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        self.summary = QLabel("")
        self.summary.setTextFormat(Qt.TextFormat.PlainText)
        self.summary.setWordWrap(True)
        self.summary.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(self.summary)
        self.references = QLabel("")
        self.references.setObjectName("muted")
        self.references.setTextFormat(Qt.TextFormat.PlainText)
        self.references.setWordWrap(True)
        layout.addWidget(self.references)
        layout.addWidget(QLabel("Prompt παραγωγής"))
        self.prompt_text = QPlainTextEdit()
        self.prompt_text.setReadOnly(True)
        self.prompt_text.setMinimumHeight(100)
        layout.addWidget(self.prompt_text, 1)
        self.toggle = QToolButton()
        self.toggle.setText("Πλήρη τεχνικά στοιχεία")
        self.toggle.setCheckable(True)
        self.toggle.toggled.connect(self._toggle)
        layout.addWidget(self.toggle)
        self.raw = QPlainTextEdit()
        self.raw.setReadOnly(True)
        self.raw.setMaximumHeight(240)
        self.raw.hide()
        layout.addWidget(self.raw)

    def set_details(self, data):
        self.data = data
        metadata = data.get("metadata") or {}
        history = data.get("history") or {}
        width, height = data.get("dimensions", (0, 0))
        cost = metadata.get("estimated_cost_usd", history.get("estimated_cost_usd"))
        source = metadata.get("source_asset_id")
        mask = {"apply": "Εφαρμόστηκε", "ignore_confirmed": "Παραλείφθηκε με ρητή επιλογή", "none": "Χωρίς μάσκα"}.get(metadata.get("mask_policy"), "Χωρίς μάσκα")
        created = format_dt(datetime.fromisoformat(data["created_at"])) if data.get("created_at") else "—"
        self.summary.setText(
            f"{data['provider']} · {data['model']}\n{width}×{height} · {history.get('operation', 'import')}\n"
            f"{created}\n"
            f"Εκτίμηση: {'άγνωστη' if cost is None else f'${cost:.3f}'}\n"
            + (f"Πηγή: {source[:12]}…\n" if source else "")
            + f"Μάσκα: {mask}"
            + (f"\nCrop: {metadata['crop_box']}" if metadata.get("crop_box") else "")
        )
        refs = metadata.get("reference_fingerprints", [])
        self.references.setText("References:\n" + "\n".join(
            f"• {ref.get('entity_name') or ref.get('entity_id') or ref['asset_id']} · "
            f"v{ref.get('entity_version') or '—'} · {role_label(ref.get('role') or 'image')}"
            for ref in refs
        ) if refs else "Δεν στάλθηκαν επιπλέον references.")
        self.prompt_text.setPlainText(data.get("prompt", ""))
        self.raw.setPlainText(json.dumps(data, indent=2, ensure_ascii=False))

    def toPlainText(self):
        return self.raw.toPlainText()

    def clear(self):
        self.data = {}
        self.summary.clear()
        self.references.clear()
        self.prompt_text.clear()
        self.raw.clear()

    def _toggle(self, checked):
        self.raw.setVisible(checked)
