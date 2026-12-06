# Cartos

Personal finance app built on a Bluecoins backup. Local-only for now.

- Plan and decisions: [`docs/plan/`](docs/plan/README.md), [`docs/decisions/`](docs/decisions/)
- Contributor/agent guide: [`AGENTS.md`](AGENTS.md)

## Quick start
Requires `uv`, `node`, `just`, `docker` and [`prek`](https://github.com/j178/prek) (`uv tool install prek`).

```sh
just setup      # install deps and git hooks
just api        # API on :8000 (docs at http://localhost:8000/docs)
just web        # app on http://localhost:5173 (proxies /api to :8000; start `just api` too)
just check      # lint, types, tests
just hooks      # run all git hooks (prek) on every file
just docker-up  # app on http://localhost:8080 (nginx proxies /api to the api service); runs the API as your user so data/ stays yours
```

Put your Bluecoins backup at `sync/bluecoins.fydb` (gitignored), or set `CARTOS_BACKUP_PATH`. To read it from Google Drive instead, see [`docs/features/drive-sync.md`](docs/features/drive-sync.md).
