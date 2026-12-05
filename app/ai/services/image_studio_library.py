"""Queries and display data for Image Studio, with no Qt or provider calls."""

from dataclasses import asdict


class ImageStudioLibrary:
    def __init__(self, service):
        self.service = service
        self.deps = service.deps

    def entities(self, series_id=None):
        rows = []
        for kind, repo in (("character", self.deps.characters), ("location", self.deps.locations), ("prop", self.deps.props)):
            rows.extend({"entity_type": kind, "id": entity.id, "name": entity.name, "version": entity.version,
                         "series_id": entity.series_id} for entity in repo.list(series_id=series_id))
        return sorted(rows, key=lambda row: (row["name"].casefold(), row["entity_type"]))

    def references(self, entity_type, entity_id):
        entity, _ = self.service._load_entity(entity_type, entity_id)
        rows = []
        for ref in self.deps.references.for_series(entity.series_id):
            owner, _ = self.service._load_entity(ref.entity_type, ref.entity_id)
            rows.append({**asdict(ref), "owner_name": owner.name, "owner_version": owner.version})
        return rows

    def images(self, entity_type, entity_id):
        return self.deps.assets.for_entity(entity_type, entity_id)

    def details(self, asset_id):
        asset = self.deps.assets.get(asset_id)
        if asset is None:
            raise ValueError("Η εικόνα δεν βρέθηκε.")
        history = self.deps.history.for_asset(asset_id)
        return {
            "asset_id": asset.id, "provider": asset.provider, "model": asset.model,
            "prompt": asset.prompt, "sha256": asset.sha256, "metadata": asset.meta_json,
            "created_at": asset.created_at.isoformat(), "dimensions": [asset.width, asset.height],
            "history": None if history is None else {
                "id": history.id, "job_id": history.job_id, "operation": history.kind,
                "parameters": history.options_json, "reference_ids": history.reference_asset_ids,
                "content_hash": history.content_hash, "estimated_cost_usd": history.cost_usd,
            },
        }
