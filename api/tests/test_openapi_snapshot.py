import json
from pathlib import Path

from cartos.main import create_app

SPEC = Path(__file__).resolve().parents[2] / "web" / "openapi.json"


def test_committed_openapi_spec_is_current() -> None:
    """Run `just gen-client` if this fails: the web client types are generated from the spec."""
    current = json.dumps(create_app().openapi(), indent=2, sort_keys=True) + "\n"
    assert SPEC.read_text() == current
