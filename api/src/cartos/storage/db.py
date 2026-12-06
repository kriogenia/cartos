"""Engine, migrations and sessions for the app database."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import ORMExecuteState, Session, sessionmaker

MIGRATIONS = Path(__file__).parent / "migrations"


def upgrade(url: str) -> None:
    """Bring the database up to the latest migration."""
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS))
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "head")


_WROTE = "cartos_wrote"


class Database:
    """The app database: creates the file, migrates it, hands out sessions.

    ``on_change`` is called after every commit that wrote something (used to back the file up
    to Google Drive, docs/features/drive-sync.md). It runs on the request thread: keep it cheap.
    """

    def __init__(self, path: Path, on_change: Callable[[], None] | None = None) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        url = f"sqlite:///{path}"
        upgrade(url)
        self.engine: Engine = create_engine(url)
        self._factory = sessionmaker(self.engine, expire_on_commit=False)
        if on_change is not None:
            _notify_on_write(self._factory, on_change)

    @contextmanager
    def session(self) -> Iterator[Session]:
        with self._factory() as session:
            yield session


def _notify_on_write(factory: sessionmaker[Session], on_change: Callable[[], None]) -> None:
    def mark(session: Session, *_: Any) -> None:
        session.info[_WROTE] = True

    def mark_statement(state: ORMExecuteState) -> None:
        if not state.is_select:
            state.session.info[_WROTE] = True

    def committed(session: Session) -> None:
        if session.info.pop(_WROTE, False):
            on_change()

    def rolled_back(session: Session) -> None:
        session.info.pop(_WROTE, None)

    event.listen(factory, "after_flush", mark)
    event.listen(factory, "do_orm_execute", mark_statement)
    event.listen(factory, "after_commit", committed)
    event.listen(factory, "after_rollback", rolled_back)
