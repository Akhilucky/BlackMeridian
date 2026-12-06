import os

from sqlalchemy import Column, MetaData, String, Table, Text, create_engine, select

from backend.core.models import MissionReport

metadata = MetaData()
reports = Table("mission_reports", metadata, Column("id", String, primary_key=True),
                Column("payload", Text, nullable=False))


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
