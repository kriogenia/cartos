from contextlib import asynccontextmanager

from app.dependencies import create_db_and_tables
from app.portfolio.entries.router import router as entries
from app.portfolio.router import router as portfolio
from fastapi import FastAPI


@asynccontextmanager
async def lifespan(_: FastAPI):
    create_db_and_tables()
    yield


app = FastAPI(lifespan=lifespan)
app.include_router(portfolio)
app.include_router(entries)
