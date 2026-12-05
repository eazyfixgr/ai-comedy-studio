"""Generation job, usage and cost repositories."""

from __future__ import annotations

from datetime import datetime, timedelta

from app.database.db import Database
from app.database.models import ApiUsage, GenerationJob, utcnow
from app.core.redaction import redact, sanitize_data


class JobRepository:
    def __init__(self, db: Database):
        self.db = db

    def create(
        self, job_type: str, title: str, provider: str = "", payload: dict | None = None,
        result: dict | None = None,
    ) -> GenerationJob:
        with self.db.session() as session:
            row = GenerationJob(
                job_type=job_type,
                title=redact(title),
                provider=redact(provider),
                payload_json=sanitize_data(payload or {}),
                result_json=sanitize_data(result or {}),
                status="queued",
            )
            session.add(row)
            session.flush()
            session.expunge(row)
            return row

    def mark_running(self, job_id: str) -> None:
        with self.db.session() as session:
            row = session.get(GenerationJob, job_id)
            if row is None:
                return
            row.status = "running"
            row.started_at = utcnow()
            row.attempts = int(row.attempts or 0) + 1

    def mark_succeeded(
        self, job_id: str, result: dict | None = None, cost_usd: float = 0.0
    ) -> None:
        with self.db.session() as session:
            row = session.get(GenerationJob, job_id)
            if row is None:
                return
            row.status = "succeeded"
            row.result_json = {**(row.result_json or {}), **sanitize_data(result or {})}
            row.cost_usd = float(cost_usd or 0.0)
            row.finished_at = utcnow()

    def update_result(self, job_id: str, updates: dict) -> None:
        with self.db.session() as session:
            row = session.get(GenerationJob, job_id)
            if row is None:
                raise ValueError("Η εργασία δεν βρέθηκε για αποθήκευση προόδου.")
            row.result_json = {**(row.result_json or {}), **sanitize_data(updates)}

    def save_checkpoint(self, job_id: str, step_id: str, result: dict) -> None:
        with self.db.session() as session:
            row = session.get(GenerationJob, job_id)
            if row is None:
                raise ValueError("Η εργασία δεν βρέθηκε για checkpoint.")
            data = dict(row.result_json or {})
            checkpoints = dict(data.get("checkpoints", {}))
            if step_id in checkpoints:
                raise ValueError("Δεν επιτρέπεται αντικατάσταση ολοκληρωμένου βήματος.")
            checkpoints[step_id] = sanitize_data(result)
            data.update(checkpoints=checkpoints, in_flight_step=None)
            row.result_json = data
            row.cost_usd = float(row.cost_usd or 0) + float(result.get("cost_usd") or 0)

    def mark_failed(self, job_id: str, error: str, report: dict | None = None) -> None:
        with self.db.session() as session:
            row = session.get(GenerationJob, job_id)
            if row is None:
                return
            row.status = "failed"
            row.error = redact(error)
            if report:
                row.result_json = {**(row.result_json or {}), "error_report": sanitize_data(report)}
            row.finished_at = utcnow()

    def mark_cancelled(self, job_id: str) -> None:
        with self.db.session() as session:
            row = session.get(GenerationJob, job_id)
            if row is None:
                return
            row.status = "cancelled"
            row.finished_at = utcnow()

    def set_progress_note(self, job_id: str, note: str) -> None:
        with self.db.session() as session:
            row = session.get(GenerationJob, job_id)
            if row is not None:
                payload = dict(row.payload_json or {})
                payload["progress_note"] = redact(note[:500])
                row.payload_json = payload

    def get(self, job_id: str) -> GenerationJob | None:
        with self.db.session() as session:
            row = session.get(GenerationJob, job_id)
            if row is not None:
                session.expunge(row)
            return row

    def list_recent(self, limit: int = 40) -> list[GenerationJob]:
        with self.db.session() as session:
            rows = (
                session.query(GenerationJob)
                .order_by(GenerationJob.created_at.desc())
                .limit(limit)
                .all()
            )
            for row in rows:
                session.expunge(row)
            return rows

    def recover_interrupted(self) -> int:
        """Called at startup: a previous crash must not leave ghost jobs running."""
        with self.db.session() as session:
            rows = (
                session.query(GenerationJob)
                .filter(GenerationJob.status.in_(("queued", "running")))
                .all()
            )
            for row in rows:
                previous_status = row.status
                row.status = "interrupted"
                row.error = "Η εφαρμογή τερματίστηκε πριν ολοκληρωθεί η εργασία."
                row.result_json = {**(row.result_json or {}), "recovered_from_status": previous_status}
                row.finished_at = utcnow()
            return len(rows)

    def find_retry(self, job_id: str) -> GenerationJob | None:
        with self.db.session() as session:
            row = session.query(GenerationJob).filter(
                GenerationJob.payload_json["retry_of"].as_string() == job_id
            ).order_by(GenerationJob.created_at.desc()).first()
            if row is not None:
                session.expunge(row)
            return row


class UsageRepository:
    def __init__(self, db: Database):
        self.db = db

    def record(
        self,
        provider: str,
        model: str,
        kind: str,
        cost_usd: float,
        quantity: float = 1.0,
        job_id: str | None = None,
    ) -> None:
        with self.db.session() as session:
            session.add(
                ApiUsage(
                    provider=provider,
                    model=model,
                    kind=kind,
                    quantity=quantity,
                    cost_usd=float(cost_usd or 0.0),
                    job_id=job_id,
                )
            )

    def total_since(self, since: datetime) -> float:
        with self.db.session() as session:
            total = (
                session.query(ApiUsage)
                .filter(ApiUsage.created_at >= since)
                .with_entities(ApiUsage.cost_usd)
                .all()
            )
            return float(sum(value or 0.0 for (value,) in total))

    def spent_today(self) -> float:
        start = utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
        return self.total_since(start)

    def spent_this_month(self) -> float:
        now = utcnow()
        start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        return self.total_since(start)

    def spent_last_days(self, days: int = 7) -> list[tuple[str, float]]:
        start = (utcnow() - timedelta(days=days)).replace(
            hour=0, minute=0, second=0, microsecond=0
        )
        with self.db.session() as session:
            rows = (
                session.query(ApiUsage)
                .filter(ApiUsage.created_at >= start)
                .all()
            )
        buckets: dict[str, float] = {}
        for row in rows:
            key = row.created_at.strftime("%Y-%m-%d") if row.created_at else "-"
            buckets[key] = buckets.get(key, 0.0) + float(row.cost_usd or 0.0)
        return sorted(buckets.items())
