"""Repository layer. UI code never writes SQL directly."""

from app.database.repositories.assets import AssetRepository
from app.database.repositories.characters import CharacterRepository
from app.database.repositories.episodes import EpisodeRepository
from app.database.repositories.history import HistoryRepository
from app.database.repositories.jobs import JobRepository, UsageRepository
from app.database.repositories.locations import LocationRepository
from app.database.repositories.props import PropRepository
from app.database.repositories.references import ReferenceRepository, ReferenceView
from app.database.repositories.series import SeriesRepository
from app.database.repositories.versions import VersionRepository

__all__ = [
    "AssetRepository",
    "CharacterRepository",
    "EpisodeRepository",
    "HistoryRepository",
    "JobRepository",
    "LocationRepository",
    "PropRepository",
    "ReferenceRepository",
    "ReferenceView",
    "SeriesRepository",
    "UsageRepository",
    "VersionRepository",
]
