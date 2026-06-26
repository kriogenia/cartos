from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.dependencies import create_db_and_tables
from app.portfolio.router import router as portfolio


@asynccontextmanager
async def lifespan(_: FastAPI):
    create_db_and_tables()
    yield


app = FastAPI(lifespan=lifespan)
app.include_router(portfolio)
