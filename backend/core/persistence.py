from __future__ import annotations

import json
import os

from sqlalchemy import Column, MetaData, String, Table, Text, create_engine, select

from backend.core.models import MissionReport

metadata = MetaData()
reports = Table("mission_reports", metadata, Column("id", String, primary_key=True),
                Column("payload", Text, nullable=False))

# Checkpoint and corresponding audit entries are committed together. The version
# column prevents a late action result from overwriting a concurrent cancellation.
from sqlalchemy import Integer, insert, update  # noqa: E402

from backend.core.models import now  # noqa: E402

jobs = Table("mission_jobs", metadata, Column("id", String, primary_key=True),
             Column("status", String, nullable=False), Column("version", Integer, nullable=False),
             Column("payload", Text, nullable=False))
audit = Table("mission_audit", metadata, Column("sequence", Integer, primary_key=True, autoincrement=True),
              Column("mission_id", String, nullable=False, index=True),
              Column("timestamp", String, nullable=False), Column("event_type", String, nullable=False),
              Column("details", Text, nullable=False))



class ReportStore:
    def __init__(self, url: str | None = None):
        self.engine = create_engine(url or os.getenv("DATABASE_URL", "sqlite:///./blackmeridian.db"))
        metadata.create_all(self.engine)

    def save(self, report: MissionReport) -> None:
        with self.engine.begin() as connection:
            connection.execute(reports.insert().values(id=report.id, payload=report.model_dump_json()))

    def get(self, report_id: str) -> MissionReport | None:
        with self.engine.connect() as connection:
            payload = connection.execute(select(reports.c.payload).where(reports.c.id == report_id)).scalar_one_or_none()
        return MissionReport.model_validate_json(payload) if payload else None

    def list(self) -> list[MissionReport]:
        with self.engine.connect() as connection:
            payloads = connection.execute(select(reports.c.payload)).scalars().all()
        return sorted((MissionReport.model_validate_json(p) for p in payloads),
                      key=lambda r: r.created_at, reverse=True)

    def create_job(self, report: MissionReport, entries: list[tuple[str, dict]]) -> None:
        with self.engine.begin() as connection:
            connection.execute(insert(jobs).values(id=report.id, status=report.status,
                                                  version=0, payload=report.model_dump_json()))
            self._audit(connection, report.id, entries)

    @staticmethod
    def _audit(connection, mission_id: str, entries: list[tuple[str, dict]]) -> None:
        for event_type, details in entries:
            connection.execute(insert(audit).values(mission_id=mission_id,
                timestamp=now().isoformat(), event_type=event_type, details=json.dumps(details)))

    def job(self, mission_id: str) -> tuple[MissionReport, int] | None:
        with self.engine.connect() as connection:
            row = connection.execute(select(jobs).where(jobs.c.id == mission_id)).mappings().first()
        return (MissionReport.model_validate_json(row["payload"]), row["version"]) if row else None

    def checkpoint(self, report: MissionReport, version: int,
                   entries: list[tuple[str, dict]]) -> bool:
        with self.engine.begin() as connection:
            result = connection.execute(update(jobs).where(
                jobs.c.id == report.id, jobs.c.version == version,
                jobs.c.status.in_(["queued", "running"])).values(
                    status=report.status, version=version + 1, payload=report.model_dump_json()))
            if result.rowcount != 1:
                return False
            self._audit(connection, report.id, entries)
        return True

    def pending(self) -> list[str]:
        with self.engine.connect() as connection:
            return list(connection.execute(select(jobs.c.id).where(
                jobs.c.status.in_(["queued", "running"]))).scalars())

    def record_audit(self, reference: str, entries: list[tuple[str, dict]]) -> None:
        with self.engine.begin() as connection:
            self._audit(connection, reference, entries)

    def audit_entries(self, mission_id: str) -> list[dict]:
        with self.engine.connect() as connection:
            rows = connection.execute(select(audit).where(
                audit.c.mission_id == mission_id).order_by(audit.c.sequence)).mappings().all()
        return [{"sequence": row["sequence"], "timestamp": row["timestamp"],
                 "event_type": row["event_type"], "details": json.loads(row["details"])}
                for row in rows]

    def all_jobs(self) -> list[MissionReport]:
        with self.engine.connect() as connection:
            payloads = connection.execute(select(jobs.c.payload)).scalars().all()
        return [MissionReport.model_validate_json(payload) for payload in payloads]
