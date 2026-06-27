# Cartos service

Backend logic for the Cartos application using a FastAPI server.

## How to run

In this development we use `uv` but you can use your own preferences. First, you need to set up the project either with `just setup` or with:

```sh
uv sync
```

Once the virtual environment is ready you can launch it with `just run` or:

```sh
uv run fastapi dev
```

## How to use

The project feature requests examples that can be run using `posting`, which is one of the project dev dependencies. To launch it use `just requests`. You can check all the endpoints in [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).
