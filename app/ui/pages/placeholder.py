"""Roadmap placeholder pages for later milestones."""

from __future__ import annotations

from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from app.ui.widgets import Badge, Card, PageHeader, SectionHeader


class PlaceholderPage(QWidget):
    def __init__(
        self,
        title: str,
        subtitle: str,
        milestone: str,
        description: str,
        features: list[str],
        footer_note: str = "",
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 18, 22, 18)
        layout.setSpacing(14)
        layout.addWidget(PageHeader(title, subtitle))

        card = Card()
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(24, 24, 24, 24)
        card_layout.setSpacing(12)
        badge_row = QWidget()
        badge_layout = QVBoxLayout(badge_row)
        badge_layout.setContentsMargins(0, 0, 0, 0)
        badge_layout.addWidget(Badge(milestone, "queued"))
        card_layout.addWidget(badge_row)
        heading = QLabel("Το επόμενο στάδιο του στούντιο")
        heading.setObjectName("heroTitle")
        card_layout.addWidget(heading)
        body = QLabel(description)
        body.setWordWrap(True)
        body.setObjectName("muted")
        card_layout.addWidget(body)

        card_layout.addWidget(SectionHeader("Προγραμματισμένα"))
        for feature in features:
            item = QLabel(f"  ·  {feature}")
            item.setWordWrap(True)
            card_layout.addWidget(item)

        if footer_note:
            footer = QLabel(footer_note)
            footer.setWordWrap(True)
            footer.setObjectName("muted")
            card_layout.addWidget(footer)

        card_layout.addStretch(1)
        layout.addWidget(card, 1)
