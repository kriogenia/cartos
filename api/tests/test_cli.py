from pathlib import Path

import pytest

from cartos.cli import main


def test_import_prints_balances(backup_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["import", "--path", str(backup_path)]) == 0
    out = capsys.readouterr().out
    assert "Fund" in out and "509.25" in out
    assert "scheduled" in out


def test_import_reports_missing_file(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["import", "--path", str(tmp_path / "nope.fydb")]) == 1
    assert "not found" in capsys.readouterr().err
