from fastapi import FastAPI

from app.routers import portfolio

app = FastAPI()
app.include_router(portfolio.router)
