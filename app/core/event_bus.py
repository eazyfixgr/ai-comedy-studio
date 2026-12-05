"""Lightweight Qt signal bus used to keep pages in sync."""

from __future__ import annotations

from PySide6.QtCore import QObject, Signal


class EventBus(QObject):
    series_changed = Signal()
    characters_changed = Signal()
    locations_changed = Signal()
    props_changed = Signal()
    jobs_changed = Signal()
    settings_changed = Signal()
    library_changed = Signal()
    navigate_requested = Signal(str)
    image_requested = Signal(str, str, str)

    def notify_entity(self, entity_type: str) -> None:
        mapping = {
            "series": self.series_changed,
            "character": self.characters_changed,
            "location": self.locations_changed,
            "prop": self.props_changed,
        }
        signal = mapping.get(entity_type)
        if signal is not None:
            signal.emit()
        self.library_changed.emit()
