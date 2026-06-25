from dataclasses import asdict
from fastapi import FastAPI

from models.request import Portfolio

app = FastAPI()


@app.post("/portfolio")
def create_portfolio(portfolio: Portfolio):
    return asdict(portfolio)
