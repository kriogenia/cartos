"""Write the OpenAPI schema as JSON: ``python -m cartos.openapi_export OUTPUT.json``."""

import json
import sys
from pathlib import Path

from cartos.main import create_app


def main(argv: list[str] | None = None) -> None:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        raise SystemExit("usage: python -m cartos.openapi_export OUTPUT.json")
    spec = json.dumps(create_app().openapi(), indent=2, sort_keys=True) + "\n"
    Path(args[0]).write_text(spec)


if __name__ == "__main__":
    main()
