set shell := ["bash", "-euo", "pipefail", "-c"]

default:
    @just --list

# Install all dependencies and git hooks
setup:
    cd api && uv sync
    cd web && npm install
    prek install

# Run the API with reload (http://localhost:8000)
api:
    cd api && uv run uvicorn cartos.main:app --reload --port 8000

# Run the web dev server (http://localhost:5173)
web:
    cd web && npm run dev

# Lint everything
lint:
    cd api && uv run ruff check . && uv run ruff format --check . && uv run mypy
    cd web && npm run lint

# Auto-format everything
fmt:
    cd api && uv run ruff check --fix . && uv run ruff format .
    cd web && npm run format

# Run all tests
test:
    cd api && uv run pytest
    cd web && npm run test

# Regenerate web/openapi.json and the typed API client from the FastAPI app
gen-client:
    cd api && uv run python -m cartos.openapi_export ../web/openapi.json
    cd web && npx --yes openapi-typescript@7.13.0 openapi.json -o src/lib/api-schema.d.ts

# Type-check the web app
typecheck-web:
    cd web && npm run check

# Run all git hooks on every file
hooks:
    prek run --all-files

# Everything CI would run
check: lint typecheck-web test

# Build and start the whole app in Docker (api :8000, web :8080)
docker-up:
    mkdir -p data
    CARTOS_UID=$(id -u) CARTOS_GID=$(id -g) docker compose up --build

docker-down:
    docker compose down
