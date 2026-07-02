from functools import lru_cache
from typing import Annotated

import sqlmodel
from fastapi import Depends
from sqlalchemy import Engine
from sqlmodel import Session, SQLModel

from app.settings import Settings


@lru_cache(1)
def get_settings() -> Settings:
    return Settings()


@lru_cache(1)
def get_engine(settings: Annotated[Settings | None, Depends(get_settings)] = None) -> Engine:
    settings = settings or get_settings()
    return sqlmodel.create_engine(settings.DB_URL, connect_args={"check_same_thread": False})


EngineDep = Annotated[Engine, Depends(get_engine)]


def create_db_and_tables(engine: Engine | None = None):
    engine = engine or get_engine()
    SQLModel.metadata.create_all(engine)


def get_session(engine: EngineDep):
    with Session(engine) as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]
