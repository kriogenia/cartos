from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from cartos.api.routers import (
    funds,
    health,
    imports,
    loans,
    overview,
    planning,
    projections,
    treasury,
)
from cartos.services.imports import LedgerStore
from cartos.settings import get_settings

# Direct browser access (e.g. the Vite dev server without its proxy) from any local port.
LOCAL_ORIGIN_REGEX = r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$"


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="Cartos API", version="0.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_origin_regex=LOCAL_ORIGIN_REGEX,
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["*"],
    )
    app.state.ledger_store = LedgerStore()
    app.include_router(health.router)
    app.include_router(imports.router)
    app.include_router(overview.router)
    app.include_router(funds.router)
    app.include_router(treasury.router)
    app.include_router(projections.router)
    app.include_router(loans.router)
    app.include_router(planning.router)
    return app


app = create_app()
