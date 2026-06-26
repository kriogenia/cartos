from fastapi import FastAPI

from app.portfolio.router import router as portfolio

app = FastAPI()
app.include_router(portfolio)
