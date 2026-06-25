from typing import Annotated
from app.internal.database import Database
from dataclasses import asdict

from fastapi import APIRouter, Depends

from app.routers.models.request import Portfolio
from app.dependencies import database

router = APIRouter()


@router.post("/portfolio")
def create_portfolio(
    portfolio: Portfolio,
    database: Annotated[Database, Depends(database)],
):
    database.new_portfolio(portfolio)
    return asdict(portfolio)
