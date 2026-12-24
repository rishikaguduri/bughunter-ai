import threading

from sqlalchemy import String, Text, create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from .config import settings
from .models import Scan


class Base(DeclarativeBase):
    pass


class RunRow(Base):
    __tablename__ = "runs"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    kind: Mapped[str] = mapped_column(String(30), index=True)
    created_at: Mapped[str] = mapped_column(String(40), index=True)
    record: Mapped[str] = mapped_column(Text)


engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,
    connect_args={"check_same_thread": False}
    if settings.database_url.startswith("sqlite")
    else {},
)
lock = threading.RLock()


def init():
    Base.metadata.create_all(engine)


def save(scan: Scan):
    with lock, Session(engine) as db:
        db.merge(
            RunRow(
                id=scan.id,
                kind=scan.kind,
                created_at=scan.created_at,
                record=scan.model_dump_json(),
            )
        )
        db.commit()


def get(run_id: str):
    with Session(engine) as db:
        row = db.get(RunRow, run_id)
        return Scan.model_validate_json(row.record) if row else None


def list_runs(include_private=False):
    with Session(engine) as db:
        q = select(RunRow).order_by(RunRow.created_at.desc()).limit(30)
        if not include_private:
            q = q.where(RunRow.kind == "demo")
        return [Scan.model_validate_json(r.record) for r in db.scalars(q)]
