"""Application context: wires storage, providers, services and the job queue."""

from __future__ import annotations

from dataclasses import dataclass

from app.ai.prompt_compiler import PromptCompiler
from app.ai.providers.registry import ProviderFactory, ProviderRegistry, provider_label
from app.ai.reference_resolver import ReferenceResolver
from app.ai.services.generation_service import GenerationDeps, GenerationService
from app.ai.services.image_studio_library import ImageStudioLibrary
from app.config import AppPaths
from app.core.event_bus import EventBus
from app.core.job_queue import JobQueue
from app.core.production_jobs import ProductionJobs
from app.core.secrets import SecretStore
from app.core.settings_store import SettingsStore
from app.database.db import Database
from app.database.repositories import (
    AssetRepository,
    CharacterRepository,
    EpisodeRepository,
    HistoryRepository,
    JobRepository,
    LocationRepository,
    PropRepository,
    ReferenceRepository,
    SeriesRepository,
    UsageRepository,
    VersionRepository,
)
from app.logging_setup import get_logger
from app.media.asset_store import AssetStore

log = get_logger("context")


@dataclass
class Repositories:
    series: SeriesRepository
    characters: CharacterRepository
    locations: LocationRepository
    props: PropRepository
    references: ReferenceRepository
    assets: AssetRepository
    episodes: EpisodeRepository
    jobs: JobRepository
    usage: UsageRepository
    versions: VersionRepository
    history: HistoryRepository


class AppContext:
    def __init__(
        self,
        paths: AppPaths,
        settings: SettingsStore,
        secrets: SecretStore,
        database: Database | None = None,
    ):
        self.paths = paths
        self.settings = settings
        self.secrets = secrets
        self.active_series_id: str | None = None
        self.paths.ensure_dirs()
        self.db = database or Database(paths.database_file)
        self.repos = Repositories(
            series=SeriesRepository(self.db),
            characters=CharacterRepository(self.db),
            locations=LocationRepository(self.db),
            props=PropRepository(self.db),
            references=ReferenceRepository(self.db),
            assets=AssetRepository(self.db),
            episodes=EpisodeRepository(self.db),
            jobs=JobRepository(self.db),
            usage=UsageRepository(self.db),
            versions=VersionRepository(self.db),
            history=HistoryRepository(self.db),
        )
        self.events = EventBus()
        self.store = AssetStore(paths, self.repos.assets)
        self.compiler = PromptCompiler()
        self.resolver = ReferenceResolver(
            self.repos.references, self.repos.assets, self.store
        )
        self.factory = ProviderFactory(settings, secrets)
        self.registry = ProviderRegistry(self.factory)
        interrupted = self.repos.jobs.recover_interrupted()
        self.interrupted_jobs = interrupted
        if interrupted:
            log.warning("Marked %s interrupted jobs from a previous run", interrupted)
        self.job_queue = JobQueue(self.repos.jobs)
        self.production = ProductionJobs(
            self.generation_deps(), self.job_queue, self.resolve_production_provider,
        )
        self.image_library = ImageStudioLibrary(self.generation_service())
        self._closed = False

    def resolve_production_provider(self, kind: str, name: str | None):
        return self.registry.resolve_vision(name) if kind == "vision" else self.registry.resolve_image(name)

    def generation_deps(self) -> GenerationDeps:
        return GenerationDeps(
            characters=self.repos.characters,
            locations=self.repos.locations,
            props=self.repos.props,
            series=self.repos.series,
            references=self.repos.references,
            assets=self.repos.assets,
            history=self.repos.history,
            usage=self.repos.usage,
            store=self.store,
            compiler=self.compiler,
            resolver=self.resolver,
        )

    def generation_service(self) -> GenerationService:
        return GenerationService(self.generation_deps())

    def reload_providers(self) -> None:
        self.factory = ProviderFactory(self.settings, self.secrets)
        self.registry = ProviderRegistry(self.factory)

    def provider_status(self) -> dict[str, dict[str, bool]]:
        return {
            kind: self.registry.availability(kind)
            for kind in ("llm", "image", "speech", "vision")
        }

    def create_provider(self, kind: str, name: str, api_key: str | None = None):
        return self.factory.create(kind, name, api_key=api_key)

    def provider_label(self, name: str) -> str:
        return provider_label(name)

    def close(self, timeout: float = 5.0) -> bool:
        if self._closed:
            return True
        stopped = self.job_queue.shutdown(timeout=timeout)
        if stopped:
            self.db.dispose()
            self._closed = True
        return stopped
